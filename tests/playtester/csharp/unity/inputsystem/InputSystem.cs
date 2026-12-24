// See ../README.md. Devices whose state changes when the next frame begins, as in Unity's Input System.
using System;
using System.Collections.Generic;
using UnityEngine.InputSystem.LowLevel;

namespace UnityEngine.InputSystem
{
    public class InputDevice { }

    public class ButtonControl
    {
        internal Func<bool> now, before;
        public bool isPressed { get { return now(); } }
        public bool wasPressedThisFrame { get { return now() && !before(); } }
    }

    public class Keyboard : InputDevice
    {
        public static Keyboard current { get; internal set; }
        internal KeyboardState state = new KeyboardState(), old = new KeyboardState();
        public event Action<char> onTextInput;
        internal void Text(char letter) { onTextInput?.Invoke(letter); }
        public ButtonControl this[Key key] { get { return new ButtonControl { now = () => state.Has(key), before = () => old.Has(key) }; } }
        public ButtonControl spaceKey { get { return this[Key.Space]; } }
        public ButtonControl upArrowKey { get { return this[Key.UpArrow]; } }
        public ButtonControl downArrowKey { get { return this[Key.DownArrow]; } }
        public ButtonControl leftArrowKey { get { return this[Key.LeftArrow]; } }
        public ButtonControl rightArrowKey { get { return this[Key.RightArrow]; } }
    }

    public class Mouse : InputDevice { public static Mouse current { get; internal set; } public MouseState state; }
    public class Gamepad : InputDevice { public static Gamepad current { get; internal set; } public GamepadState state; }

    public class InputSettings : Object
    {
        public enum BackgroundBehavior { ResetAndDisableNonBackgroundDevices, ResetAndDisableAllDevices, IgnoreFocus }
        public BackgroundBehavior backgroundBehavior { get; set; }
    }

    public static class InputSystem
    {
        static readonly Queue<Action> events = new Queue<Action>();
        public static InputSettings settings { get; } = new InputSettings();

        static InputSystem()
        {
            Player.BeforeUpdate += () =>
            {
                if (Keyboard.current != null) Keyboard.current.old = Keyboard.current.state;
                while (events.Count > 0) events.Dequeue()();
            };
        }

        public static TDevice AddDevice<TDevice>(string name = null) where TDevice : InputDevice
        {
            var device = Activator.CreateInstance<TDevice>();
            if (device is Keyboard k) Keyboard.current = k;
            if (device is Mouse m) Mouse.current = m;
            if (device is Gamepad g) Gamepad.current = g;
            return device;
        }

        public static void QueueStateEvent<TState>(InputDevice device, TState state, double time = -1) where TState : struct, IInputStateTypeInfo
        {
            if (device == null) throw new ArgumentNullException(nameof(device));
            events.Enqueue(() =>
            {
                if (state is KeyboardState k) ((Keyboard)device).state = k;
                if (state is MouseState m) ((Mouse)device).state = m;
                if (state is GamepadState g) ((Gamepad)device).state = g;
            });
        }

        public static void QueueTextEvent(Keyboard device, char character, double time = -1) { events.Enqueue(() => device.Text(character)); }
    }

    public enum Key
    {
        None, Space, Enter, Tab, Backquote, Quote, Semicolon, Comma, Period, Slash, Backslash, LeftBracket, RightBracket, Minus, Equals,
        A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T, U, V, W, X, Y, Z, Digit1, Digit2, Digit3, Digit4, Digit5, Digit6,
        Digit7, Digit8, Digit9, Digit0, LeftShift, RightShift, LeftAlt, RightAlt, LeftCtrl, RightCtrl, LeftMeta, RightMeta, ContextMenu,
        Escape, LeftArrow, RightArrow, UpArrow, DownArrow, Backspace, PageDown, PageUp, Home, End, Insert, Delete, NumpadMultiply, NumpadPlus,
        F1, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11, F12,
    }
}

namespace UnityEngine.InputSystem.LowLevel
{
    public interface IInputStateTypeInfo { }

    public struct KeyboardState : IInputStateTypeInfo
    {
        HashSet<Key> keys;
        public KeyboardState(params Key[] pressedKeys) { keys = new HashSet<Key>(pressedKeys); }
        internal bool Has(Key key) { return keys != null && keys.Contains(key); }
    }

    public enum MouseButton { Left, Right, Middle, Forward, Back }

    public struct MouseState : IInputStateTypeInfo
    {
        public Vector2 position, delta, scroll;
        public ushort buttons;
        public MouseState WithButton(MouseButton button, bool state = true) { if (state) buttons |= (ushort)(1 << (int)button); return this; }
    }

    public enum GamepadButton { DpadUp, DpadDown, DpadLeft, DpadRight, North, East, South, West, LeftStick, RightStick, LeftShoulder, RightShoulder, Start, Select }

    public struct GamepadState : IInputStateTypeInfo
    {
        public uint buttons;
        public Vector2 leftStick, rightStick;
        public float leftTrigger, rightTrigger;
        public GamepadState WithButton(GamepadButton button, bool value = true) { if (value) buttons |= 1u << (int)button; return this; }
    }
}
