// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.Scripting;

// Without this, a build may leave out the whole assembly, because no scene and no script of the game points to it.
[assembly: AlwaysLinkAssembly]
[assembly: InternalsVisibleTo("Playtester.InputSystem")]
[assembly: InternalsVisibleTo("Playtester.UI")]

namespace Playtester
{
    /// <summary>
    /// Lets an agent play a Unity game. It starts by itself when the playtester command has started the game, and otherwise it
    /// does nothing: no object, no connection. To name your actions and texts, call UnityPlaytest.Describe.
    /// </summary>
    public static class UnityPlaytest
    {
        /// <summary>One frame is this much game time, however long the computer needs for it.</summary>
        internal const float Step = 1f / 60;

        static readonly List<Action<Playtest>> descriptions = new List<Action<Playtest>>();
        static readonly List<Action<VirtualInput>> devices = new List<Action<VirtualInput>>();

        /// <summary>True while an agent plays. A game may skip its login or its adverts then.</summary>
        public static bool IsPlaying { get { return Input != null; } }

        /// <summary>What the agent holds, or null if no agent plays.</summary>
        public static VirtualInput Input { get; internal set; }

        /// <summary>What Unity's older input makes of it. Null if no agent plays.</summary>
        public static InputNames Names { get; internal set; }

        /// <summary>What is written on the screen, if a part that knows about user interfaces is there.</summary>
        internal static Func<Picture, string> ScreenText;

        /// <summary>
        /// Names your actions, texts and how to start again. Call it before the first frame has ended: in Awake or Start, or in
        /// a method with [RuntimeInitializeOnLoadMethod]. The function runs only if an agent plays.
        /// </summary>
        public static void Describe(Action<Playtest> description)
        {
            if (Runner.Greeted) Debug.LogWarning("playtester: Describe came after the first frame, which is too late. Call it in Awake or Start.");
            else descriptions.Add(description);
        }

        /// <summary>For play.OnReset, if your game keeps nothing outside its scenes: loads the first scene again.</summary>
        public static void LoadFirstScene()
        {
            Time.timeScale = 1;
            SceneManager.LoadScene(0);
        }

        internal static void AddDevice(Action<VirtualInput> tell) { devices.Add(tell); }
        internal static void SetScreenText(Func<Picture, string> text) { ScreenText = text; }

        internal static void Tell(Playtest play)
        {
            foreach (Action<Playtest> description in descriptions) description(play);
        }

        internal static void TellDevices(VirtualInput input)
        {
            foreach (Action<VirtualInput> tell in devices) tell(input);
        }

        // In the editor, what is static may live on from the last time somebody pressed Play.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Forget()
        {
            descriptions.Clear();
            devices.Clear();
            Input = null;
            Names = null;
            ScreenText = null;
            Runner.Greeted = false;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Begin()
        {
            string address = Environment.GetEnvironmentVariable("PLAYTESTER_ADDRESS");
            string token = Environment.GetEnvironmentVariable("PLAYTESTER_TOKEN");
#if UNITY_EDITOR
            // The menu Playtester > Connect leaves them here, for this one time.
            if (string.IsNullOrEmpty(address))
            {
                address = UnityEditor.SessionState.GetString(EditorAddress, "");
                token = UnityEditor.SessionState.GetString(EditorToken, "");
            }
            UnityEditor.SessionState.EraseString(EditorAddress);
            UnityEditor.SessionState.EraseString(EditorToken);
#endif
            if (string.IsNullOrEmpty(address)) return;
            var holder = new GameObject("Playtester");
            UnityEngine.Object.DontDestroyOnLoad(holder);
            holder.AddComponent<Runner>().Begin(address, token);
        }

#if UNITY_EDITOR
        public const string EditorAddress = "Playtester.Address", EditorToken = "Playtester.Token";
#endif
    }

    /// <summary>Stands behind the game while an agent plays: it holds the frames, and is the bridge to the session.</summary>
    [DefaultExecutionOrder(-32000)]
    [AddComponentMenu("")]
    sealed class Runner : MonoBehaviour, IEngine
    {
        internal static bool Greeted;

        readonly Playtest play = new Playtest();
        Session session;
        Texture2D texture;
        MouseMessages mouseMessages;
        bool canSee;

        internal void Begin(string address, string token)
        {
            // Without a graphics card (-nographics) nothing is drawn, and Unity never says that a frame has ended.
            canSee = SystemInfo.graphicsDeviceType != GraphicsDeviceType.Null && !Application.isBatchMode;
            Application.runInBackground = true;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            AudioListener.volume = 0;
            Application.logMessageReceivedThreaded += Hear;
            Application.quitting += Closes;
            UnityPlaytest.Input = play.Input;
            UnityPlaytest.Names = new InputNames(play.Input, ProjectAxes());
            mouseMessages = new MouseMessages(play.Input);
            session = Session.Start(play, this, address, token);
            if (session != null) StartCoroutine(Frames());
        }

        // The game is started in the project's folder, by the editor and by the playtester command alike.
        static string ProjectAxes()
        {
            try
            {
                const string file = "ProjectSettings/InputManager.asset";
                return File.Exists(file) ? File.ReadAllText(file) : null;
            }
            catch (Exception)
            {
                return null; // the axes of a new project are a good guess
            }
        }

        void Update()
        {
            // From here on, Unity counts the same time for each frame. A game may have changed it.
            Time.captureDeltaTime = UnityPlaytest.Step;
            UnityPlaytest.Names.NextFrame(UnityPlaytest.Step);
            mouseMessages.Send();
        }

        IEnumerator Frames()
        {
            var end = new WaitForEndOfFrame();
            yield return null; // the first scene has run its Awake and Start by now
            Describe();
            while (!session.Ended)
            {
                if (canSee) yield return end;
                else yield return null;
                session.FrameDone(UnityPlaytest.Step);
                Greeted = true;
#if UNITY_EDITOR
                if (session.Waiting && !Application.isBatchMode)
                {
                    PauseEditor();
                    yield return null;
                    UnityPlaytest.TellDevices(play.Input);
                    continue;
                }
#endif
                // The whole game waits here: this is its main thread.
                while (session.Waiting) session.Serve(-1);
                UnityPlaytest.TellDevices(play.Input);
            }
        }

        void Describe()
        {
            try
            {
                UnityPlaytest.Tell(play);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
            }
            if (play.Text == null && UnityPlaytest.ScreenText != null) play.Text = () => UnityPlaytest.ScreenText(session.Seen);
            Func<IDictionary<string, object>> own = play.State;
            play.State = () =>
            {
                // The report is easier to read if it says where in the game something happened.
                IDictionary<string, object> state = own == null ? null : own();
                var all = state == null ? new Dictionary<string, object>() : new Dictionary<string, object>(state);
                if (!all.ContainsKey("scene")) all["scene"] = SceneManager.GetActiveScene().name;
                return all;
            };
        }

#if UNITY_EDITOR
        // Waiting on the main thread would freeze the whole editor. Its own pause button does the same and lets a person look round.
        void PauseEditor()
        {
            UnityEditor.EditorApplication.isPaused = true;
            UnityEditor.EditorApplication.update += ServeWhilePaused;
        }

        void ServeWhilePaused()
        {
            if (session != null && session.Waiting) session.Serve(0);
            if (session != null && session.Waiting) return;
            UnityEditor.EditorApplication.update -= ServeWhilePaused;
            UnityEditor.EditorApplication.isPaused = false;
        }
#endif

        void Hear(string message, string trace, LogType type)
        {
            if (type == LogType.Log || type == LogType.Warning) return;
            play.Problem(string.IsNullOrEmpty(trace) ? message : message + "\n" + trace.TrimEnd());
        }

        void Closes()
        {
            if (session != null) session.GameCloses();
        }

        void OnDestroy()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.update -= ServeWhilePaused;
#endif
            Application.logMessageReceivedThreaded -= Hear;
            Application.quitting -= Closes;
            Time.captureDeltaTime = 0;
            if (session != null) session.Dispose();
        }

        public string Name { get { return "unity " + Application.unityVersion; } }
        public string GameName { get { return Application.productName; } }
        public string GameVersion { get { return Application.version; } }
        public bool CanSee { get { return canSee; } }
        public bool HasMouse { get { return true; } }
        public bool HasPad { get { return true; } }
        public bool HasKey(string key) { return UnityKeys.Has(key); }

        public string NobodyLooked
        {
            get
            {
                return "The agent pressed a control, but the game did not ask for the keyboard, mouse or gamepad through playtester. "
                       + "If your scripts are in an assembly definition, add Playtester.Input to its references. Scripts that write "
                       + "UnityEngine.Input in full, and compiled plugins, are not heard.";
            }
        }

        public Picture Look()
        {
            int width = Screen.width, height = Screen.height;
            if (texture == null || texture.width != width || texture.height != height)
            {
                if (texture != null) Destroy(texture);
                texture = new Texture2D(width, height, TextureFormat.RGBA32, false);
            }
            texture.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
            return Picture.FromRgba(width, height, texture.GetRawTextureData(), true);
        }

        public void Log(string message) { Debug.Log(message); }

        public void Quit()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }
    }
}
