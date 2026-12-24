// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;

namespace Playtester
{
    /// <summary>
    /// Unity's older input asks for names: "Jump", "Horizontal", "left ctrl", "mouse 0". This knows what they mean, from the
    /// project's own ProjectSettings/InputManager.asset. It needs no engine, so it is tested without Unity.
    /// </summary>
    public sealed class InputNames
    {
        sealed class Axis
        {
            public string Name = "", Negative = "", Positive = "", OtherNegative = "", OtherPositive = "";
            public float Gravity, Dead, Sensitivity;
            public bool Snap, Invert;
            public int Type, Number;
            public float Value;
        }

        const int Buttons = 0, MouseMovement = 1, Joystick = 2;

        // What the project's file says for a new project, for when that file cannot be read.
        const string Usual = @"
  - m_Name: Horizontal|negativeButton: left|positiveButton: right|altNegativeButton: a|altPositiveButton: d|gravity: 3|dead: 0.001|sensitivity: 3|snap: 1
  - m_Name: Vertical|negativeButton: down|positiveButton: up|altNegativeButton: s|altPositiveButton: w|gravity: 3|dead: 0.001|sensitivity: 3|snap: 1
  - m_Name: Fire1|positiveButton: left ctrl|altPositiveButton: mouse 0|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Fire2|positiveButton: left alt|altPositiveButton: mouse 1|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Fire3|positiveButton: left shift|altPositiveButton: mouse 2|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Jump|positiveButton: space|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Mouse X|sensitivity: 0.1|type: 1|axis: 0
  - m_Name: Mouse Y|sensitivity: 0.1|type: 1|axis: 1
  - m_Name: Mouse ScrollWheel|sensitivity: 0.1|type: 1|axis: 2
  - m_Name: Horizontal|dead: 0.19|sensitivity: 1|type: 2|axis: 0
  - m_Name: Vertical|dead: 0.19|sensitivity: 1|invert: 1|type: 2|axis: 1
  - m_Name: Fire1|positiveButton: joystick button 0|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Fire2|positiveButton: joystick button 1|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Fire3|positiveButton: joystick button 2|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Jump|positiveButton: joystick button 3|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Submit|positiveButton: return|altPositiveButton: joystick button 0|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Submit|positiveButton: enter|altPositiveButton: space|gravity: 1000|dead: 0.001|sensitivity: 1000
  - m_Name: Cancel|positiveButton: escape|altPositiveButton: joystick button 1|gravity: 1000|dead: 0.001|sensitivity: 1000";

        static readonly Dictionary<string, string> KeyNames = new Dictionary<string, string>
        {
            { "return", "enter" }, { "left ctrl", "ctrl" }, { "left shift", "shift" }, { "left alt", "alt" },
            { "right ctrl", "right_ctrl" }, { "right shift", "right_shift" }, { "right alt", "right_alt" },
            { "page up", "page_up" }, { "page down", "page_down" }, { "equals", "=" }, { "minus", "-" },
        };

        // The usual order of an Xbox gamepad.
        static readonly string[] PadNumbers = { "a", "b", "x", "y", "lb", "rb", "back", "start", "left_stick", "right_stick" };

        readonly List<Axis> axes = new List<Axis>();
        readonly VirtualInput input;

        /// <summary>From the text of InputManager.asset. Null, or a text without axes, gives those of a new project.</summary>
        public InputNames(VirtualInput input, string asset)
        {
            this.input = input;
            Read(asset ?? "");
            if (axes.Count == 0) Read(Usual.Replace("|", "\n    "));
        }

        void Read(string asset)
        {
            Axis axis = null;
            foreach (string line in asset.Split('\n'))
            {
                string text = line.Trim();
                if (text.StartsWith("- ", StringComparison.Ordinal))
                {
                    axis = new Axis();
                    axes.Add(axis);
                    text = text.Substring(2);
                }
                int colon = text.IndexOf(':');
                if (axis == null || colon < 0) continue;
                string value = text.Substring(colon + 1).Trim().Trim('\'', '"');
                switch (text.Substring(0, colon))
                {
                    case "m_Name": axis.Name = value; break;
                    case "negativeButton": axis.Negative = value; break;
                    case "positiveButton": axis.Positive = value; break;
                    case "altNegativeButton": axis.OtherNegative = value; break;
                    case "altPositiveButton": axis.OtherPositive = value; break;
                    case "gravity": axis.Gravity = Number(value); break;
                    case "dead": axis.Dead = Number(value); break;
                    case "sensitivity": axis.Sensitivity = Number(value); break;
                    case "snap": axis.Snap = value == "1"; break;
                    case "invert": axis.Invert = value == "1"; break;
                    case "type": axis.Type = (int)Number(value); break;
                    case "axis": axis.Number = (int)Number(value); break;
                }
            }
            axes.RemoveAll(one => one.Name.Length == 0);
        }

        static float Number(string text)
        {
            float.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out float number);
            return number;
        }

        /// <summary>Moves the smooth values on. Call it once, at the start of each frame.</summary>
        public void NextFrame(float seconds)
        {
            foreach (Axis axis in axes)
            {
                if (axis.Type != Buttons) continue;
                float goal = Goal(axis);
                if (goal == 0) axis.Value = Toward(axis.Value, 0, axis.Gravity * seconds);
                else
                {
                    if (axis.Snap && axis.Value * goal < 0) axis.Value = 0;
                    axis.Value = Toward(axis.Value, goal, axis.Sensitivity * seconds);
                }
            }
        }

        static float Toward(float value, float goal, float step)
        {
            return Math.Abs(goal - value) <= step ? goal : value + Math.Sign(goal - value) * step;
        }

        float Goal(Axis axis)
        {
            bool more = Held(axis.Positive) || Held(axis.OtherPositive), less = Held(axis.Negative) || Held(axis.OtherNegative);
            return more == less ? 0 : more != axis.Invert ? 1 : -1;
        }

        /// <summary>Input.GetAxis, or Input.GetAxisRaw. Of several axes with the same name, the strongest counts.</summary>
        public float GetAxis(string name, bool raw)
        {
            input.Reads++;
            float strongest = 0;
            bool found = false;
            foreach (Axis axis in axes)
            {
                if (axis.Name != name) continue;
                found = true;
                float value = Value(axis, raw);
                if (Math.Abs(value) > Math.Abs(strongest)) strongest = value;
            }
            return found ? strongest : throw Unknown(name);
        }

        float Value(Axis axis, bool raw)
        {
            float value;
            switch (axis.Type)
            {
                case MouseMovement:
                    // Unity counts half of each pixel. Up is positive.
                    value = axis.Number == 0 ? input.MouseMovedX * 0.5f : axis.Number == 1 ? -input.MouseMovedY * 0.5f : -input.ScrolledDown;
                    return value * axis.Sensitivity * (axis.Invert ? -1 : 1);
                case Joystick:
                    // Down is positive on a real stick, which is why projects turn it round.
                    value = axis.Number == 0 ? input.LeftX : axis.Number == 1 ? -input.LeftY
                        : axis.Number == 3 ? input.RightX : axis.Number == 4 ? -input.RightY : 0;
                    if (Math.Abs(value) < axis.Dead) return 0;
                    return Math.Max(-1, Math.Min(1, value * axis.Sensitivity)) * (axis.Invert ? -1 : 1);
                default:
                    value = raw ? Goal(axis) : axis.Value;
                    return Math.Abs(value) < axis.Dead ? 0 : value;
            }
        }

        static ArgumentException Unknown(string name)
        {
            return new ArgumentException("Input Axis " + name + " is not setup.\n To change the input settings use: Edit -> "
                                         + "Settings -> Input");
        }

        public bool Button(string name) { return AnyButton(name, Held); }
        public bool ButtonPressed(string name) { return AnyButton(name, Pressed); }
        public bool ButtonReleased(string name) { return AnyButton(name, Released); }

        bool AnyButton(string name, Func<string, bool> asks)
        {
            input.Reads++;
            bool found = false, yes = false;
            foreach (Axis axis in axes)
            {
                if (axis.Name != name) continue;
                found = true;
                yes |= axis.Type == Buttons && (asks(axis.Positive) || asks(axis.OtherPositive) || asks(axis.Negative)
                                                || asks(axis.OtherNegative));
            }
            return found ? yes : throw Unknown(name);
        }

        /// <summary>A key by Unity's name for it, such as "left ctrl", "mouse 0" or "joystick button 1".</summary>
        public bool Held(string name) { return Ask(name, input.Key, input.Mouse, input.Pad); }
        public bool Pressed(string name) { return Ask(name, input.KeyPressed, input.MousePressed, input.PadPressed); }
        public bool Released(string name) { return Ask(name, input.KeyReleased, input.MouseReleased, input.PadReleased); }

        static bool Ask(string name, Func<string, bool> key, Func<string, bool> mouse, Func<string, bool> pad)
        {
            if (name.Length == 0) return false;
            if (name.StartsWith("mouse ", StringComparison.Ordinal))
            {
                int number = (int)Number(name.Substring(6));
                return number < VirtualInput.MouseButtons.Length && mouse(VirtualInput.MouseButtons[number]);
            }
            if (name.StartsWith("joystick", StringComparison.Ordinal))
            {
                int number = (int)Number(name.Substring(name.LastIndexOf(' ') + 1));
                return number < PadNumbers.Length && pad(PadNumbers[number]);
            }
            return key(KeyNames.TryGetValue(name, out string ours) ? ours : name);
        }

        /// <summary>Unity's number for a gamepad button, KeyCode.JoystickButton0 and so on.</summary>
        public static string PadButton(int number) { return number < PadNumbers.Length ? PadNumbers[number] : ""; }
    }
}
