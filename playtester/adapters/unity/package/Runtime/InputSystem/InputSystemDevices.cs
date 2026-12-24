// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.Scripting;

[assembly: AlwaysLinkAssembly]

namespace Playtester
{
    /// <summary>
    /// The agent's keyboard, mouse and gamepad for Unity's newer Input System. They are devices like any other, so input actions,
    /// Keyboard.current and PlayerInput all work without a change.
    /// </summary>
    static class InputSystemDevices
    {
        const float Notch = 120;

        static Keyboard keyboard;
        static Mouse mouse;
        static Gamepad pad;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Begin()
        {
            keyboard = null;
            mouse = null;
            pad = null;
            if (!UnityPlaytest.IsPlaying) return;
            // The window is often not in front, and on a server there is no window manager at all. In the editor these settings
            // are a file of the project, so they are put back afterwards.
            InputSettings settings = InputSystem.settings;
            InputSettings.BackgroundBehavior before = settings.backgroundBehavior;
            settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            Application.quitting += () => settings.backgroundBehavior = before;
            // The devices that are there already, because a PlayerInput may have taken them when the scene was loaded.
            keyboard = Keyboard.current ?? InputSystem.AddDevice<Keyboard>("Playtester Keyboard");
            mouse = Mouse.current ?? InputSystem.AddDevice<Mouse>("Playtester Mouse");
            UnityPlaytest.AddDevice(Tell);
        }

        static void Tell(VirtualInput input)
        {
            input.Reads++; // devices are always heard, so there is nothing to warn about
            var keys = new List<Key>();
            foreach (string name in input.Keys)
            {
                Key key = Find(name);
                if (key != Key.None) keys.Add(key);
            }
            InputSystem.QueueStateEvent(keyboard, new KeyboardState(keys.ToArray()));
            foreach (char letter in input.Typed) InputSystem.QueueTextEvent(keyboard, letter);

            int reads = input.Reads;
            MouseState state = new MouseState
            {
                position = new Vector2(input.MouseX, Screen.height - input.MouseY),
                delta = new Vector2(input.MouseMovedX, -input.MouseMovedY),
                scroll = new Vector2(input.ScrolledRight, -input.ScrolledDown) * Notch,
            };
            state = state.WithButton(MouseButton.Left, input.Mouse("left")).WithButton(MouseButton.Right, input.Mouse("right"))
                .WithButton(MouseButton.Middle, input.Mouse("middle"));
            InputSystem.QueueStateEvent(mouse, state);

            if (input.PadConnected) TellPad(input);
            input.Reads = reads;
        }

        static void TellPad(VirtualInput input)
        {
            if (pad == null) pad = InputSystem.AddDevice<Gamepad>("Playtester Gamepad");
            var state = new GamepadState
            {
                leftStick = new Vector2(input.LeftX, input.LeftY),
                rightStick = new Vector2(input.RightX, input.RightY),
                leftTrigger = input.Pad("lt") ? 1 : 0,
                rightTrigger = input.Pad("rt") ? 1 : 0,
            };
            state = state.WithButton(GamepadButton.South, input.Pad("a")).WithButton(GamepadButton.East, input.Pad("b"))
                .WithButton(GamepadButton.West, input.Pad("x")).WithButton(GamepadButton.North, input.Pad("y"))
                .WithButton(GamepadButton.LeftShoulder, input.Pad("lb")).WithButton(GamepadButton.RightShoulder, input.Pad("rb"))
                .WithButton(GamepadButton.Select, input.Pad("back")).WithButton(GamepadButton.Start, input.Pad("start"))
                .WithButton(GamepadButton.LeftStick, input.Pad("left_stick"))
                .WithButton(GamepadButton.RightStick, input.Pad("right_stick"))
                .WithButton(GamepadButton.DpadUp, input.Pad("dpad_up")).WithButton(GamepadButton.DpadDown, input.Pad("dpad_down"))
                .WithButton(GamepadButton.DpadLeft, input.Pad("dpad_left"))
                .WithButton(GamepadButton.DpadRight, input.Pad("dpad_right"));
            InputSystem.QueueStateEvent(pad, state);
        }

        static readonly Dictionary<string, Key> Names = new Dictionary<string, Key>
        {
            { "up", Key.UpArrow }, { "down", Key.DownArrow }, { "left", Key.LeftArrow }, { "right", Key.RightArrow },
            { "space", Key.Space }, { "enter", Key.Enter }, { "escape", Key.Escape }, { "tab", Key.Tab },
            { "backspace", Key.Backspace }, { "delete", Key.Delete }, { "insert", Key.Insert }, { "home", Key.Home },
            { "end", Key.End }, { "page_up", Key.PageUp }, { "page_down", Key.PageDown }, { "shift", Key.LeftShift },
            { "ctrl", Key.LeftCtrl }, { "alt", Key.LeftAlt }, { "right_shift", Key.RightShift }, { "right_ctrl", Key.RightCtrl },
            { "right_alt", Key.RightAlt }, { "-", Key.Minus }, { "=", Key.Equals }, { "+", Key.NumpadPlus },
            { "*", Key.NumpadMultiply }, { ",", Key.Comma }, { ".", Key.Period }, { "/", Key.Slash }, { ";", Key.Semicolon },
            { "'", Key.Quote }, { "[", Key.LeftBracket }, { "]", Key.RightBracket }, { "\\", Key.Backslash }, { "`", Key.Backquote },
            { "0", Key.Digit0 }, // the Input System puts 0 after 9
        };

        static Key Find(string name)
        {
            if (Names.TryGetValue(name, out Key key)) return key;
            if (name.Length == 1 && name[0] >= 'a' && name[0] <= 'z') return Key.A + (name[0] - 'a');
            if (name.Length == 1 && name[0] >= '1' && name[0] <= '9') return Key.Digit1 + (name[0] - '1');
            if (name[0] == 'f' && int.TryParse(name.Substring(1), out int number) && number >= 1 && number <= 12) return Key.F1 + (number - 1);
            return Key.None;
        }
    }
}
