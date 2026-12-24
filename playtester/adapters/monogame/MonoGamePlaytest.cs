// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using RealInput = Microsoft.Xna.Framework.Input;

namespace Playtester
{
    /// <summary>
    /// Lets an agent play a MonoGame game. In Program.cs, write MonoGamePlaytest.Run(game) in place of game.Run(). Without the
    /// variable PLAYTESTER_ADDRESS this is the same as game.Run().
    /// </summary>
    public static class MonoGamePlaytest
    {
        internal static VirtualInput Input;
        internal static Game Game;

        /// <summary>Runs the game. The function names your actions and texts; without it, an agent sees pictures and has controls.</summary>
        public static void Run(Game game, Action<Playtest> describe = null)
        {
            if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("PLAYTESTER_ADDRESS")))
            {
                game.Run();
                return;
            }
            Silence();
            var play = new Playtest();
            describe?.Invoke(play);
            var engine = new MonoGameEngine(game);
            Session session = Session.Start(play, engine);
            if (session == null) return;
            Game = game;
            Input = play.Input;
            engine.Attach(session, play);
            game.Run();
        }

        // An agent hears nothing, and time jumps while it plays. A server often has no sound card at all, and then MonoGame
        // stops with an error at the first sound. So the sound library gets its own silent device. It is a C library, and on
        // Linux and macOS it does not see the variables that .NET sets.
        static void Silence()
        {
            const string name = "ALSOFT_DRIVERS", silent = "null";
            if (Environment.GetEnvironmentVariable(name) != null) return;
            Environment.SetEnvironmentVariable(name, silent);
            if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows)) return;
            try
            {
                setenv(name, silent, 1);
            }
            catch (Exception error) when (error is DllNotFoundException || error is EntryPointNotFoundException)
            {
                Console.Error.WriteLine("playtester: the game may need a sound card: " + error.Message);
            }
        }

        [DllImport("libc")]
        static extern int setenv(string name, string value, int overwrite);
    }

    /// <summary>What MonoGame does for a playtest. It is a component of the game: MonoGame calls it after each Update and Draw.</summary>
    sealed class MonoGameEngine : IEngine, IUpdateable, IDrawable, IGameComponent
    {
        const BindingFlags Hidden = BindingFlags.Instance | BindingFlags.NonPublic;

        // These three only make things nicer: speed, a window without focus, and text fields. If a version of MonoGame has
        // other names for them, the game runs in real time, or a text field stays empty, and all else works.
        static readonly FieldInfo Accumulated = typeof(Game).GetField("_accumulatedElapsedTime", Hidden);
        static readonly FieldInfo Platform = typeof(Game).GetField("Platform", Hidden);
        static readonly MethodInfo TextInput = typeof(GameWindow).GetMethod("OnTextInput", Hidden);
        static readonly MethodInfo KeyDown = typeof(GameWindow).GetMethod("OnKeyDown", Hidden);
        static readonly MethodInfo KeyUp = typeof(GameWindow).GetMethod("OnKeyUp", Hidden);

        readonly Game game;
        readonly HashSet<string> told = new HashSet<string>();
        Session session;
        Playtest play;
        double seconds;
        byte[] pixels;
        bool updated, drawn;

        public MonoGameEngine(Game game) { this.game = game; }

        public void Attach(Session started, Playtest playtest)
        {
            session = started;
            play = playtest;
            game.Components.Add(this);
            game.Exiting += (sender, args) => session.GameCloses();
            // A component hears nothing if the game's own Update or Draw does not call the one it overrides.
            var watch = new Thread(() =>
            {
                Thread.Sleep(30000);
                if (!updated) Log("playtester: no frame yet. Does Update in your game end with base.Update(gameTime)?");
                else if (!drawn) Log("playtester: no picture yet. Does Draw in your game end with base.Draw(gameTime)?");
            });
            watch.IsBackground = true;
            watch.Start();
        }

        public void Initialize() { }

        public void Update(GameTime time)
        {
            updated = true;
            seconds += time.ElapsedGameTime.TotalSeconds;
            // Each update stands for the same time, however long the computer needs for it. So two playtests are alike.
            game.IsFixedTimeStep = true;
            game.InactiveSleepTime = TimeSpan.Zero;
            // On a slow machine MonoGame would now catch up with more updates before it draws. For an agent nothing is late:
            // one update, one picture.
            Accumulated?.SetValue(game, TimeSpan.Zero);
        }

        public void Draw(GameTime time)
        {
            drawn = true;
            session.FrameDone(seconds);
            seconds = 0;
            if (session.Waiting)
            {
                game.GraphicsDevice.Present(); // so that a person who looks on sees this frame, not the one before
                while (session.Waiting) session.Serve(-1);
            }
            if (session.Ended) return;
            TellWindow();
            StayActive();
            // The time that went by while the agent was thinking never happened, and the next update is due now.
            game.ResetElapsedTime();
            Accumulated?.SetValue(game, game.TargetElapsedTime);
        }

        // Some games stop when their window is not in front. For an agent it always is.
        void StayActive()
        {
            if (game.IsActive) return;
            object platform = Platform?.GetValue(game);
            platform?.GetType().GetProperty("IsActive")?.SetValue(platform, true);
        }

        // Text fields do not ask for keys. They wait for the window to tell them.
        void TellWindow()
        {
            VirtualInput input = play.Input;
            var held = new List<string>(input.Keys);
            foreach (string key in held)
                if (told.Add(key)) Tell(KeyDown, new InputKeyEventArgs(MonoGameKeys.Find(key)));
            foreach (string key in new List<string>(told))
                if (!held.Contains(key))
                {
                    told.Remove(key);
                    Tell(KeyUp, new InputKeyEventArgs(MonoGameKeys.Find(key)));
                }
            foreach (char letter in input.Typed)
                Tell(TextInput, new TextInputEventArgs(letter, MonoGameKeys.Find(char.ToLowerInvariant(letter).ToString())));
        }

        void Tell(MethodInfo method, object what)
        {
            try
            {
                method?.Invoke(game.Window, new[] { what });
            }
            catch (TargetInvocationException error)
            {
                play.Problem((error.InnerException ?? error).ToString());
            }
        }

        public string Name { get { return "monogame " + typeof(Game).Assembly.GetName().Version.ToString(3); } }

        public string GameName
        {
            get
            {
                // Without a title of its own, the window has the name of the library that holds the game. The program's is better.
                string title = game.Window == null ? null : game.Window.Title, library = game.GetType().Assembly.GetName().Name;
                if (!string.IsNullOrEmpty(title) && title != library) return title;
                Assembly program = Assembly.GetEntryAssembly();
                return program == null ? library : program.GetName().Name;
            }
        }

        public string GameVersion
        {
            get
            {
                Version version = game.GetType().Assembly.GetName().Version;
                return version == null ? null : version.ToString(3);
            }
        }

        public bool CanSee { get { return true; } }
        public bool HasMouse { get { return true; } }
        public bool HasPad { get { return true; } }
        public bool HasKey(string key) { return MonoGameKeys.Find(key) != RealInput.Keys.None; }

        public string NobodyLooked
        {
            get
            {
                return "The agent pressed a control, but the game did not ask for the keyboard, mouse or gamepad through "
                       + "playtester. Is Playtester/PlaytestInput.cs in the project of the code that reads the input? Code that "
                       + "writes Microsoft.Xna.Framework.Input.Keyboard in full, and libraries, are not heard.";
            }
        }

        public Picture Look()
        {
            GraphicsDevice device = game.GraphicsDevice;
            int width = device.PresentationParameters.BackBufferWidth, height = device.PresentationParameters.BackBufferHeight;
            int size = width * height * 4;
            if (pixels == null || pixels.Length != size) pixels = new byte[size];
            device.GetBackBufferData(pixels);
            SurfaceFormat format = device.PresentationParameters.BackBufferFormat;
            if (format == SurfaceFormat.Bgra32 || format == SurfaceFormat.Bgr32)
                for (int i = 0; i < size; i += 4) (pixels[i], pixels[i + 2]) = (pixels[i + 2], pixels[i]);
            return Picture.FromRgba(width, height, pixels);
        }

        public void Log(string message) { Console.Error.WriteLine(message); }

        public void Quit()
        {
            game.Exit();
            // A game may ask "Are you sure?" and stay. Nobody is there to answer.
            var last = new Thread(() =>
            {
                Thread.Sleep(5000);
                Environment.Exit(0);
            });
            last.IsBackground = true;
            last.Start();
        }

        // Last of all components, so that the picture is complete.
        public int UpdateOrder { get { return int.MaxValue; } }
        public int DrawOrder { get { return int.MaxValue; } }
        public bool Enabled { get { return true; } }
        public bool Visible { get { return true; } }
        public event EventHandler<EventArgs> EnabledChanged { add { } remove { } }
        public event EventHandler<EventArgs> UpdateOrderChanged { add { } remove { } }
        public event EventHandler<EventArgs> VisibleChanged { add { } remove { } }
        public event EventHandler<EventArgs> DrawOrderChanged { add { } remove { } }
    }

    /// <summary>MonoGame's name for each key of the protocol.</summary>
    static class MonoGameKeys
    {
        static readonly Dictionary<string, RealInput.Keys> Names = new Dictionary<string, RealInput.Keys>
        {
            { "up", RealInput.Keys.Up }, { "down", RealInput.Keys.Down }, { "left", RealInput.Keys.Left },
            { "right", RealInput.Keys.Right }, { "space", RealInput.Keys.Space }, { " ", RealInput.Keys.Space },
            { "enter", RealInput.Keys.Enter }, { "\n", RealInput.Keys.Enter }, { "escape", RealInput.Keys.Escape },
            { "tab", RealInput.Keys.Tab }, { "\t", RealInput.Keys.Tab }, { "backspace", RealInput.Keys.Back },
            { "delete", RealInput.Keys.Delete }, { "insert", RealInput.Keys.Insert }, { "home", RealInput.Keys.Home },
            { "end", RealInput.Keys.End }, { "page_up", RealInput.Keys.PageUp }, { "page_down", RealInput.Keys.PageDown },
            { "shift", RealInput.Keys.LeftShift }, { "ctrl", RealInput.Keys.LeftControl }, { "alt", RealInput.Keys.LeftAlt },
            { "right_shift", RealInput.Keys.RightShift }, { "right_ctrl", RealInput.Keys.RightControl },
            { "right_alt", RealInput.Keys.RightAlt }, { "-", RealInput.Keys.OemMinus }, { "=", RealInput.Keys.OemPlus },
            { "+", RealInput.Keys.Add }, { "*", RealInput.Keys.Multiply }, { ",", RealInput.Keys.OemComma },
            { ".", RealInput.Keys.OemPeriod }, { "/", RealInput.Keys.OemQuestion }, { ";", RealInput.Keys.OemSemicolon },
            { "'", RealInput.Keys.OemQuotes }, { "[", RealInput.Keys.OemOpenBrackets },
            { "]", RealInput.Keys.OemCloseBrackets }, { "\\", RealInput.Keys.OemPipe }, { "`", RealInput.Keys.OemTilde },
        };

        public static RealInput.Keys Find(string key)
        {
            if (Names.TryGetValue(key, out RealInput.Keys found)) return found;
            if (key.Length == 1 && key[0] >= 'a' && key[0] <= 'z') return RealInput.Keys.A + (key[0] - 'a');
            if (key.Length == 1 && key[0] >= '0' && key[0] <= '9') return RealInput.Keys.D0 + (key[0] - '0');
            if (key[0] == 'f' && int.TryParse(key.Substring(1), out int number) && number >= 1 && number <= 12)
                return RealInput.Keys.F1 + (number - 1);
            return RealInput.Keys.None;
        }
    }
}
