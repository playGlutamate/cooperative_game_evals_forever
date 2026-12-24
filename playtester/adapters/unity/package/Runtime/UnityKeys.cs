// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System.Collections.Generic;
using UnityEngine;

namespace Playtester
{
    /// <summary>The protocol's name for each of Unity's KeyCodes.</summary>
    public static class UnityKeys
    {
        static readonly Dictionary<KeyCode, string> Names = new Dictionary<KeyCode, string>
        {
            { KeyCode.UpArrow, "up" }, { KeyCode.DownArrow, "down" }, { KeyCode.LeftArrow, "left" }, { KeyCode.RightArrow, "right" },
            { KeyCode.Space, "space" }, { KeyCode.Return, "enter" }, { KeyCode.Escape, "escape" }, { KeyCode.Tab, "tab" },
            { KeyCode.Backspace, "backspace" }, { KeyCode.Delete, "delete" }, { KeyCode.Insert, "insert" }, { KeyCode.Home, "home" },
            { KeyCode.End, "end" }, { KeyCode.PageUp, "page_up" }, { KeyCode.PageDown, "page_down" }, { KeyCode.LeftShift, "shift" },
            { KeyCode.LeftControl, "ctrl" }, { KeyCode.LeftAlt, "alt" }, { KeyCode.RightShift, "right_shift" },
            { KeyCode.RightControl, "right_ctrl" }, { KeyCode.RightAlt, "right_alt" }, { KeyCode.Minus, "-" }, { KeyCode.Equals, "=" },
            { KeyCode.Plus, "+" }, { KeyCode.Asterisk, "*" }, { KeyCode.Comma, "," }, { KeyCode.Period, "." }, { KeyCode.Slash, "/" },
            { KeyCode.Semicolon, ";" }, { KeyCode.Quote, "'" }, { KeyCode.LeftBracket, "[" }, { KeyCode.RightBracket, "]" },
            { KeyCode.Backslash, "\\" }, { KeyCode.BackQuote, "`" },
        };

        /// <summary>The name, or an empty text for a key that an agent does not have.</summary>
        public static string Name(KeyCode key)
        {
            if (Names.TryGetValue(key, out string name)) return name;
            if (key >= KeyCode.A && key <= KeyCode.Z) return ((char)('a' + (key - KeyCode.A))).ToString();
            if (key >= KeyCode.Alpha0 && key <= KeyCode.Alpha9) return ((char)('0' + (key - KeyCode.Alpha0))).ToString();
            if (key >= KeyCode.F1 && key <= KeyCode.F12) return "f" + (key - KeyCode.F1 + 1);
            return "";
        }

        public static bool Has(string name)
        {
            return name.Length > 1 || (name[0] >= 'a' && name[0] <= 'z') || (name[0] >= '0' && name[0] <= '9')
                   || Names.ContainsValue(name);
        }
    }
}
