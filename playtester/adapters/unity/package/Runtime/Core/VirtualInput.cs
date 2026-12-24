// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;

namespace Playtester
{
    /// <summary>
    /// The keyboard, mouse and gamepad that the agent holds. It changes only between two frames. Keys and buttons have the
    /// names of the protocol, such as "space" or "dpad_up".
    /// </summary>
    public sealed class VirtualInput
    {
        /// <summary>The keys that have a name. Any other key is the character printed on it.</summary>
        public static readonly string[] NamedKeys =
        {
            "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12", "up", "down", "left", "right", "space",
            "enter", "escape", "tab", "backspace", "delete", "insert", "home", "end", "page_up", "page_down", "shift", "ctrl",
            "alt", "right_shift", "right_ctrl", "right_alt",
        };

        public static readonly string[] MouseButtons = { "left", "right", "middle" };

        public static readonly string[] PadButtons =
        {
            "a", "b", "x", "y", "lb", "rb", "lt", "rt", "back", "start", "left_stick", "right_stick", "dpad_up", "dpad_down",
            "dpad_left", "dpad_right",
        };

        readonly List<string> hands = new List<string>(); // each key once for every player who holds it
        readonly HashSet<string> keys = new HashSet<string>(), keysBefore = new HashSet<string>();
        readonly HashSet<string> mouse = new HashSet<string>(), mouseBefore = new HashSet<string>();
        readonly HashSet<string> pad = new HashSet<string>(), padBefore = new HashSet<string>();

        /// <summary>Where the mouse is, in pixels of the game's own picture, from the top left corner.</summary>
        public float MouseX { get; private set; }
        public float MouseY { get; private set; }

        /// <summary>How far the mouse moved since the frame before.</summary>
        public float MouseMovedX { get; private set; }
        public float MouseMovedY { get; private set; }

        /// <summary>Notches of the wheel since the frame before. Down and right are positive.</summary>
        public float ScrolledDown { get; private set; }
        public float ScrolledRight { get; private set; }

        /// <summary>All notches since the game started, for engines that count them.</summary>
        public float TotalDown { get; private set; }
        public float TotalRight { get; private set; }

        /// <summary>The sticks, from -1 to 1. Up and right are positive.</summary>
        public float LeftX { get; private set; }
        public float LeftY { get; private set; }
        public float RightX { get; private set; }
        public float RightY { get; private set; }

        /// <summary>What was typed in this frame.</summary>
        public string Typed { get; private set; } = "";

        /// <summary>How often the game asked for a key, a button or the mouse. Zero means that the agent presses in vain.</summary>
        public int Reads { get; set; }

        /// <summary>
        /// True from the first time that the agent takes the gamepad. Before that none is plugged in, because many games stop
        /// listening to the keyboard when they find one.
        /// </summary>
        public bool PadConnected { get; private set; }

        public IEnumerable<string> Keys { get { return keys; } }

        public bool Key(string name) { Reads++; return keys.Contains(name); }
        public bool KeyPressed(string name) { Reads++; return keys.Contains(name) && !keysBefore.Contains(name); }
        public bool KeyReleased(string name) { Reads++; return !keys.Contains(name) && keysBefore.Contains(name); }
        public bool Mouse(string name) { Reads++; return mouse.Contains(name); }
        public bool MousePressed(string name) { Reads++; return mouse.Contains(name) && !mouseBefore.Contains(name); }
        public bool MouseReleased(string name) { Reads++; return !mouse.Contains(name) && mouseBefore.Contains(name); }
        public bool Pad(string name) { Reads++; return pad.Contains(name); }
        public bool PadPressed(string name) { Reads++; return pad.Contains(name) && !padBefore.Contains(name); }
        public bool PadReleased(string name) { Reads++; return !pad.Contains(name) && padBefore.Contains(name); }
        public bool AnyHeld { get { Reads++; return keys.Count + mouse.Count + pad.Count > 0; } }
        public bool AnyPressed
        {
            get { Reads++; return !keys.IsSubsetOf(keysBefore) || !mouse.IsSubsetOf(mouseBefore) || !pad.IsSubsetOf(padBefore); }
        }

        /// <summary>A frame is over: what was new in it is not new any more.</summary>
        public void NextFrame()
        {
            Copy(keys, keysBefore);
            Copy(mouse, mouseBefore);
            Copy(pad, padBefore);
            MouseMovedX = MouseMovedY = ScrolledDown = ScrolledRight = 0;
            Typed = "";
        }

        static void Copy(HashSet<string> from, HashSet<string> to)
        {
            to.Clear();
            to.UnionWith(from);
        }

        public void HoldKeys(IEnumerable<string> names)
        {
            foreach (string name in names)
            {
                hands.Add(name);
                keys.Add(name);
            }
        }

        /// <summary>Lets go of keys that HoldKeys took. A key that another player holds as well stays down.</summary>
        public void ReleaseKeys(IEnumerable<string> names)
        {
            foreach (string name in names)
            {
                hands.Remove(name);
                if (!hands.Contains(name)) keys.Remove(name);
            }
        }

        public void HoldMouse(string button) { mouse.Add(button); }

        public void HoldPad(IEnumerable<string> names, float leftX, float leftY, float rightX, float rightY)
        {
            PadConnected = true;
            pad.UnionWith(names);
            LeftX = leftX;
            LeftY = leftY;
            RightX = rightX;
            RightY = rightY;
        }

        public void MoveMouse(float x, float y)
        {
            MouseMovedX += x - MouseX;
            MouseMovedY += y - MouseY;
            MouseX = x;
            MouseY = y;
        }

        /// <summary>For a game that puts the mouse somewhere itself, such as back into the middle. This is not a movement.</summary>
        public void PlaceMouse(float x, float y)
        {
            MouseX = x;
            MouseY = y;
        }

        public void Scroll(float down, float right)
        {
            ScrolledDown += down;
            ScrolledRight += right;
            TotalDown += down;
            TotalRight += right;
        }

        public void Type(string text) { Typed += text; }

        /// <summary>Lets go of the mouse and the gamepad.</summary>
        public void ReleaseButtons()
        {
            mouse.Clear();
            pad.Clear();
            LeftX = LeftY = RightX = RightY = 0;
        }

        /// <summary>True for a name of the protocol, or one printed character.</summary>
        public static bool IsKey(string name)
        {
            if (Array.IndexOf(NamedKeys, name) >= 0) return true;
            return name.Length == 1 && name[0] > ' ' && name[0] != 127 && !(name[0] >= 'A' && name[0] <= 'Z');
        }
    }
}
