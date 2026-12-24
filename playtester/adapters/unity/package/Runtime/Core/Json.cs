// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace Playtester
{
    /// <summary>What went wrong while reading a message.</summary>
    public sealed class JsonException : Exception
    {
        public JsonException(string message) : base(message) { }
    }

    /// <summary>
    /// A small JSON reader and writer without reflection, so that nothing is lost when Unity strips unused code.
    /// It reads into Dictionary, List, string, double, bool and null, and writes any dictionary, list or plain value.
    /// </summary>
    public static class Json
    {
        const int MaxDepth = 64;

        public static string Write(object value)
        {
            var text = new StringBuilder();
            Write(text, value, 0);
            return text.ToString();
        }

        static void Write(StringBuilder text, object value, int depth)
        {
            if (depth > MaxDepth) throw new JsonException("The value is nested too deeply, or holds itself");
            switch (value)
            {
                case null: text.Append("null"); return;
                case string s: WriteString(text, s); return;
                case char c: WriteString(text, c.ToString()); return;
                case bool b: text.Append(b ? "true" : "false"); return;
                case float f: WriteNumber(text, f, f.ToString("R", CultureInfo.InvariantCulture)); return;
                case double d: WriteNumber(text, d, d.ToString("R", CultureInfo.InvariantCulture)); return;
                case Enum e: WriteString(text, e.ToString()); return;
                case int _:
                case long _:
                case short _:
                case byte _:
                case sbyte _:
                case ushort _:
                case uint _:
                case ulong _:
                case decimal _:
                    text.Append(((IFormattable)value).ToString(null, CultureInfo.InvariantCulture)); return;
                case IDictionary map:
                    text.Append('{');
                    bool firstPair = true;
                    foreach (DictionaryEntry pair in map)
                    {
                        if (!firstPair) text.Append(',');
                        firstPair = false;
                        WriteString(text, Convert.ToString(pair.Key, CultureInfo.InvariantCulture));
                        text.Append(':');
                        Write(text, pair.Value, depth + 1);
                    }
                    text.Append('}');
                    return;
                case IEnumerable list:
                    text.Append('[');
                    bool firstItem = true;
                    foreach (object item in list)
                    {
                        if (!firstItem) text.Append(',');
                        firstItem = false;
                        Write(text, item, depth + 1);
                    }
                    text.Append(']');
                    return;
                default: WriteString(text, value.ToString()); return;
            }
        }

        static void WriteNumber(StringBuilder text, double value, string written)
        {
            text.Append(double.IsNaN(value) || double.IsInfinity(value) ? "null" : written);
        }

        static void WriteString(StringBuilder text, string value)
        {
            text.Append('"');
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                if (c == '"' || c == '\\') text.Append('\\').Append(c);
                else if (c == '\n') text.Append("\\n");
                else if (c == '\r') text.Append("\\r");
                else if (c == '\t') text.Append("\\t");
                else if (char.IsHighSurrogate(c) && i + 1 < value.Length && char.IsLowSurrogate(value[i + 1]))
                    text.Append(c).Append(value[++i]);
                else if (c < ' ' || char.IsSurrogate(c)) text.Append("\\u").Append(((int)c).ToString("x4"));
                else text.Append(c);
            }
            text.Append('"');
        }

        public static object Read(string text)
        {
            int at = 0;
            object value = ReadValue(text, ref at, 0);
            SkipSpace(text, ref at);
            if (at != text.Length) throw Wrong(at);
            return value;
        }

        static JsonException Wrong(int at)
        {
            return new JsonException("This is not JSON, at character " + (at + 1).ToString(CultureInfo.InvariantCulture));
        }

        static void SkipSpace(string text, ref int at)
        {
            while (at < text.Length && (text[at] == ' ' || text[at] == '\t' || text[at] == '\n' || text[at] == '\r')) at++;
        }

        static object ReadValue(string text, ref int at, int depth)
        {
            if (depth > MaxDepth) throw new JsonException("The message is nested too deeply");
            SkipSpace(text, ref at);
            if (at >= text.Length) throw Wrong(at);
            char c = text[at];
            if (c == '{')
            {
                var map = new Dictionary<string, object>();
                at++;
                SkipSpace(text, ref at);
                if (at < text.Length && text[at] == '}') { at++; return map; }
                while (true)
                {
                    SkipSpace(text, ref at);
                    if (at >= text.Length || text[at] != '"') throw Wrong(at);
                    string key = ReadString(text, ref at);
                    SkipSpace(text, ref at);
                    if (at >= text.Length || text[at] != ':') throw Wrong(at);
                    at++;
                    map[key] = ReadValue(text, ref at, depth + 1);
                    if (Ends(text, ref at, '}')) return map;
                }
            }
            if (c == '[')
            {
                var list = new List<object>();
                at++;
                SkipSpace(text, ref at);
                if (at < text.Length && text[at] == ']') { at++; return list; }
                while (true)
                {
                    list.Add(ReadValue(text, ref at, depth + 1));
                    if (Ends(text, ref at, ']')) return list;
                }
            }
            if (c == '"') return ReadString(text, ref at);
            if (Word(text, ref at, "true")) return true;
            if (Word(text, ref at, "false")) return false;
            if (Word(text, ref at, "null")) return null;
            return ReadNumber(text, ref at);
        }

        static bool Ends(string text, ref int at, char close)
        {
            SkipSpace(text, ref at);
            if (at >= text.Length || (text[at] != ',' && text[at] != close)) throw Wrong(at);
            return text[at++] == close;
        }

        static bool Word(string text, ref int at, string word)
        {
            if (string.CompareOrdinal(text, at, word, 0, word.Length) != 0) return false;
            at += word.Length;
            return true;
        }

        static object ReadNumber(string text, ref int at)
        {
            int start = at;
            while (at < text.Length && "+-.0123456789eE".IndexOf(text[at]) >= 0) at++;
            if (at == start || !double.TryParse(text.Substring(start, at - start), NumberStyles.Float,
                    CultureInfo.InvariantCulture, out double number)) throw Wrong(start);
            return number;
        }

        static string ReadString(string text, ref int at)
        {
            var result = new StringBuilder();
            at++;
            while (at < text.Length)
            {
                char c = text[at++];
                if (c == '"') return result.ToString();
                if (c != '\\') { result.Append(c); continue; }
                if (at >= text.Length) break;
                char escaped = text[at++];
                switch (escaped)
                {
                    case 'n': result.Append('\n'); break;
                    case 't': result.Append('\t'); break;
                    case 'r': result.Append('\r'); break;
                    case 'b': result.Append('\b'); break;
                    case 'f': result.Append('\f'); break;
                    case '"':
                    case '\\':
                    case '/': result.Append(escaped); break;
                    case 'u':
                        if (at + 4 > text.Length || !ushort.TryParse(text.Substring(at, 4), NumberStyles.AllowHexSpecifier,
                                CultureInfo.InvariantCulture, out ushort code)) throw Wrong(at);
                        result.Append((char)code);
                        at += 4;
                        break;
                    default: throw Wrong(at - 1);
                }
            }
            throw Wrong(at);
        }
    }
}
