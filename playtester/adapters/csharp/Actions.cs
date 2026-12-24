// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;

namespace Playtester
{
    /// <summary>Throw this in an action that cannot be done now. The player reads the sentence: "There is a wall."</summary>
    public sealed class CannotDoException : Exception
    {
        public CannotDoException(string message) : base(message) { }
    }

    /// <summary>How the game stands.</summary>
    public enum GameStatus { Playing, Won, Lost, Over }

    /// <summary>One thing that an action must be told, such as a direction. Make it with Arg.Choice, Arg.Number and so on.</summary>
    public sealed class Arg
    {
        public readonly string Name;
        internal readonly string Kind;
        internal readonly Dictionary<string, object> Schema;
        internal readonly string[] Choices;
        internal readonly double Least, Most;
        internal bool MayBeLeftOut;

        Arg(string name, string kind, string description, string[] choices, double least, double most)
        {
            Name = name;
            Kind = kind;
            Choices = choices;
            Least = least;
            Most = most;
            Schema = new Dictionary<string, object> { { "type", kind } };
            if (!string.IsNullOrEmpty(description)) Schema["description"] = description;
            if (choices != null) Schema["enum"] = choices;
            if (!double.IsInfinity(least)) Schema["minimum"] = least;
            if (!double.IsInfinity(most)) Schema["maximum"] = most;
        }

        const double Any = double.PositiveInfinity;

        /// <summary>One of a few words: Arg.Choice("direction", "Where to", "up", "down").</summary>
        public static Arg Choice(string name, string description, params string[] choices)
        {
            return new Arg(name, "string", description, choices, -Any, Any);
        }

        public static Arg Text(string name, string description = null)
        {
            return new Arg(name, "string", description, null, -Any, Any);
        }

        public static Arg Whole(string name, string description = null, int least = int.MinValue, int most = int.MaxValue)
        {
            return new Arg(name, "integer", description, null, least == int.MinValue ? -Any : least,
                most == int.MaxValue ? Any : most);
        }

        public static Arg Number(string name, string description = null, double least = -Any, double most = Any)
        {
            return new Arg(name, "number", description, null, least, most);
        }

        public static Arg Flag(string name, string description = null)
        {
            return new Arg(name, "boolean", description, null, -Any, Any);
        }

        internal static Arg List(string name, string description, Dictionary<string, object> items)
        {
            var arg = new Arg(name, "array", description, null, -Any, Any);
            arg.Schema["items"] = items;
            return arg;
        }

        /// <summary>The player may leave this one out.</summary>
        public Arg Optional()
        {
            MayBeLeftOut = true;
            return this;
        }

        internal string Problem(object value)
        {
            switch (Kind)
            {
                case "string":
                    if (!(value is string text)) return Name + " must be a text.";
                    if (Choices != null && Array.IndexOf(Choices, text) < 0)
                        return Name + " must be one of: " + string.Join(", ", Choices) + ".";
                    return null;
                case "boolean": return value is bool ? null : Name + " must be true or false.";
                case "array": return value is List<object> ? null : Name + " must be a list.";
                default:
                    if (!(value is double number)) return Name + " must be a number.";
                    if (Kind == "integer" && (number != Math.Floor(number) || Math.Abs(number) > int.MaxValue))
                        return Name + " must be a whole number.";
                    if (number < Least) return Name + " must be at least " + Least.ToString(CultureInfo.InvariantCulture) + ".";
                    if (number > Most) return Name + " must be at most " + Most.ToString(CultureInfo.InvariantCulture) + ".";
                    return null;
            }
        }
    }

    /// <summary>What the player said with an action. It has been checked: each value has the right kind and range.</summary>
    public sealed class Arguments
    {
        readonly Dictionary<string, object> values;

        /// <summary>Who acts, in a game that names its players. Otherwise null.</summary>
        public string Player { get; internal set; }

        internal Arguments(Dictionary<string, object> values) { this.values = values; }

        public bool Has(string name) { return values.TryGetValue(name, out object value) && value != null; }
        public string Text(string name, string otherwise = "") { return Has(name) ? (string)values[name] : otherwise; }
        public double Number(string name, double otherwise = 0) { return Has(name) ? (double)values[name] : otherwise; }
        public int Whole(string name, int otherwise = 0) { return Has(name) ? (int)(double)values[name] : otherwise; }
        public bool Flag(string name, bool otherwise = false) { return Has(name) ? (bool)values[name] : otherwise; }

        /// <summary>A list as the message held it.</summary>
        internal List<object> List(string name) { return Has(name) ? (List<object>)values[name] : new List<object>(); }
    }

    /// <summary>Something that a player can do. Playtest.Action makes one.</summary>
    public sealed class GameAction
    {
        public readonly string Name;
        public readonly string Description;
        internal readonly Arg[] Args;
        internal readonly Action<Arguments> Do;
        internal double Seconds = 0.25;
        internal double MostSeconds = 0.25;
        internal Func<bool> Done;
        internal bool UntilRest;

        internal GameAction(string name, string description, Action<Arguments> act, Arg[] args)
        {
            bool good = !string.IsNullOrEmpty(name) && name.Length <= 64;
            foreach (char c in name ?? "")
                good &= (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-';
            if (!good) throw new ArgumentException("An action's name has 1 to 64 letters, digits, _ or -: \"" + name + "\"");
            Name = name;
            Description = description ?? "";
            Do = act ?? throw new ArgumentNullException(nameof(act));
            Args = args ?? new Arg[0];
        }

        /// <summary>How long the game runs on before the player sees the result. Without this it is a quarter of a second.</summary>
        public GameAction Lasts(double seconds)
        {
            Seconds = MostSeconds = seconds;
            Done = null;
            return this;
        }

        /// <summary>The game runs on until this is true, such as () => !hero.IsWalking, but not longer than the given time.</summary>
        public GameAction Until(Func<bool> done, double mostSeconds = 10)
        {
            Done = done;
            Seconds = 0;
            MostSeconds = mostSeconds;
            return this;
        }

        internal Dictionary<string, object> Describe()
        {
            var result = new Dictionary<string, object> { { "name", Name }, { "description", Description } };
            if (Args.Length == 0) return result;
            var properties = new Dictionary<string, object>();
            var required = new List<string>();
            foreach (Arg arg in Args)
            {
                properties[arg.Name] = arg.Schema;
                if (!arg.MayBeLeftOut) required.Add(arg.Name);
            }
            result["arguments"] = new Dictionary<string, object>
            {
                { "type", "object" }, { "properties", properties }, { "required", required },
            };
            return result;
        }

        /// <summary>Checks what the player said. Throws CannotDoException with a sentence for the player if it is wrong.</summary>
        internal Arguments Check(object said)
        {
            var values = said as Dictionary<string, object>;
            if (said != null && values == null) throw new CannotDoException("The arguments must be an object.");
            values = values ?? new Dictionary<string, object>();
            foreach (Arg arg in Args)
            {
                if (!values.TryGetValue(arg.Name, out object value) || value == null)
                {
                    if (!arg.MayBeLeftOut) throw new CannotDoException(Name + " needs " + arg.Name + ".");
                    continue;
                }
                string problem = arg.Problem(value);
                if (problem != null) throw new CannotDoException(problem);
            }
            return new Arguments(values);
        }
    }
}
