// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
//
// The next three lines are the trick. In every file of this project, Keyboard, Mouse and GamePad now mean the classes below.
// While an agent plays, they answer with what the agent holds. Otherwise they pass each call on to MonoGame unchanged.
global using GamePad = Playtester.PlaytestGamePad;
global using Keyboard = Playtester.PlaytestKeyboard;
global using Mouse = Playtester.PlaytestMouse;

#nullable disable
using System;
using System.Collections.Generic;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Input;
using Real = Microsoft.Xna.Framework.Input;

namespace Playtester
{
    public static class PlaytestKeyboard
    {
        public static KeyboardState GetState()
        {
            VirtualInput input = MonoGamePlaytest.Input;
            if (input == null) return Real.Keyboard.GetState();
            input.Reads++;
            var keys = new List<Keys>();
            foreach (string key in input.Keys) keys.Add(MonoGameKeys.Find(key));
            return new KeyboardState(keys.ToArray());
        }

        public static KeyboardState GetState(PlayerIndex player) { return GetState(); }
    }

    public static class PlaytestMouse
    {
        const int Notch = 120;

        public static MouseState GetState()
        {
            return MonoGamePlaytest.Input == null ? Real.Mouse.GetState() : GetState(MonoGamePlaytest.Game.Window);
        }

        public static MouseState GetState(GameWindow window)
        {
            VirtualInput input = MonoGamePlaytest.Input;
            if (input == null) return Real.Mouse.GetState(window);
            Vector2 scale = Scale();
            return new MouseState((int)(input.MouseX * scale.X), (int)(input.MouseY * scale.Y), (int)(-input.TotalDown * Notch),
                Held(input, "left"), Held(input, "middle"), Held(input, "right"), ButtonState.Released, ButtonState.Released,
                (int)(input.TotalRight * Notch));
        }

        static ButtonState Held(VirtualInput input, string button)
        {
            return input.Mouse(button) ? ButtonState.Pressed : ButtonState.Released;
        }

        // From pixels of the picture to pixels of the window. They differ if the game draws smaller than its window.
        static Vector2 Scale()
        {
            Game game = MonoGamePlaytest.Game;
            var picture = game.GraphicsDevice.PresentationParameters;
            Rectangle window = game.Window.ClientBounds;
            if (window.Width < 1 || window.Height < 1) return Vector2.One;
            return new Vector2((float)window.Width / picture.BackBufferWidth, (float)window.Height / picture.BackBufferHeight);
        }

        public static void SetPosition(int x, int y)
        {
            VirtualInput input = MonoGamePlaytest.Input;
            if (input == null)
            {
                Real.Mouse.SetPosition(x, y);
                return;
            }
            Vector2 scale = Scale();
            input.PlaceMouse(x / scale.X, y / scale.Y);
        }

        public static void SetCursor(MouseCursor cursor) { Real.Mouse.SetCursor(cursor); }

        public static IntPtr WindowHandle
        {
            get { return Real.Mouse.WindowHandle; }
            set { Real.Mouse.WindowHandle = value; }
        }
    }

    public static class PlaytestGamePad
    {
        static readonly KeyValuePair<string, Buttons>[] Names =
        {
            Pair("a", Buttons.A), Pair("b", Buttons.B), Pair("x", Buttons.X), Pair("y", Buttons.Y),
            Pair("lb", Buttons.LeftShoulder), Pair("rb", Buttons.RightShoulder), Pair("back", Buttons.Back),
            Pair("start", Buttons.Start), Pair("lt", Buttons.LeftTrigger), Pair("rt", Buttons.RightTrigger),
            Pair("left_stick", Buttons.LeftStick), Pair("right_stick", Buttons.RightStick),
        };

        static KeyValuePair<string, Buttons> Pair(string name, Buttons button)
        {
            return new KeyValuePair<string, Buttons>(name, button);
        }

        public static int MaximumGamePadCount { get { return Real.GamePad.MaximumGamePadCount; } }

        public static GamePadState GetState(PlayerIndex player) { return GetState((int)player); }
        public static GamePadState GetState(int player) { return GetState(player, GamePadDeadZone.IndependentAxes); }
        public static GamePadState GetState(PlayerIndex player, GamePadDeadZone zone) { return GetState((int)player, zone); }
        public static GamePadState GetState(int player, GamePadDeadZone zone) { return GetState(player, zone, zone); }

        public static GamePadState GetState(PlayerIndex player, GamePadDeadZone left, GamePadDeadZone right)
        {
            return GetState((int)player, left, right);
        }

        public static GamePadState GetState(int player, GamePadDeadZone left, GamePadDeadZone right)
        {
            VirtualInput input = MonoGamePlaytest.Input;
            if (input == null) return Real.GamePad.GetState(player, left, right);
            input.Reads++;
            if (player != 0 || !input.PadConnected) return GamePadState.Default;
            Buttons held = 0;
            foreach (KeyValuePair<string, Buttons> name in Names)
                if (input.Pad(name.Key)) held |= name.Value;
            return new GamePadState(
                new GamePadThumbSticks(new Vector2(input.LeftX, input.LeftY), new Vector2(input.RightX, input.RightY)),
                new GamePadTriggers(input.Pad("lt") ? 1 : 0, input.Pad("rt") ? 1 : 0), new GamePadButtons(held),
                new GamePadDPad(Held(input, "dpad_up"), Held(input, "dpad_down"), Held(input, "dpad_left"), Held(input, "dpad_right")));
        }

        static ButtonState Held(VirtualInput input, string button)
        {
            return input.Pad(button) ? ButtonState.Pressed : ButtonState.Released;
        }

        public static GamePadCapabilities GetCapabilities(PlayerIndex player) { return Real.GamePad.GetCapabilities(player); }
        public static GamePadCapabilities GetCapabilities(int player) { return Real.GamePad.GetCapabilities(player); }

        public static bool SetVibration(PlayerIndex player, float left, float right)
        {
            return SetVibration((int)player, left, right, 0, 0);
        }

        public static bool SetVibration(int player, float left, float right) { return SetVibration(player, left, right, 0, 0); }

        public static bool SetVibration(PlayerIndex player, float left, float right, float leftTrigger, float rightTrigger)
        {
            return SetVibration((int)player, left, right, leftTrigger, rightTrigger);
        }

        public static bool SetVibration(int player, float left, float right, float leftTrigger, float rightTrigger)
        {
            return MonoGamePlaytest.Input != null || Real.GamePad.SetVibration(player, left, right, leftTrigger, rightTrigger);
        }
    }
}
