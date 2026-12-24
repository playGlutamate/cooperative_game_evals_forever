// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;

namespace Playtester
{
    /// <summary>
    /// What your game tells a player, and what a player can do. Everything here is optional: without it, an agent sees
    /// pictures and has a keyboard, a mouse and a gamepad.
    /// </summary>
    public sealed class Playtest
    {
        const int MostProblems = 50, LongestProblem = 2000;

        internal readonly List<GameAction> Actions = new List<GameAction>();
        internal readonly VirtualInput Input = new VirtualInput();
        internal Timeline Timeline; // the hands of the player who acts
        internal Action<int?> ResetGame;
        internal bool TakesSeed;
        internal Func<bool> ResetDone;
        readonly Dictionary<string, List<string>> events = new Dictionary<string, List<string>>();
        readonly List<string> problems = new List<string>();
        readonly List<int> repeats = new List<int>(); // for each problem, how often it came again

        public Playtest() { Players(); }

        internal string[] Seats;

        /// <summary>
        /// For a game with several players on one screen: their names. Each is played by an agent of its own. Then
        /// `said.Player` in an action says who acts, and TextFor, StatusFor and AvailableFor say what each one knows.
        /// </summary>
        public void Players(params string[] names)
        {
            Seats = names.Length == 0 ? new[] { "" } : names;
            events.Clear();
            foreach (string name in Seats) events.Add(name, new List<string>());
            Timeline = new Timeline(Input);
        }

        /// <summary>Who may act now, in a game with turns. Without it, everybody may, and those who act together act at once.</summary>
        public Func<IEnumerable<string>> Turn { get; set; }

        /// <summary>What one player can know now. Without it, Text counts for all.</summary>
        public Func<string, string> TextFor { get; set; }

        /// <summary>How the game stands for one player: won for one can be lost for another. Without it, Status counts for all.</summary>
        public Func<string, GameStatus> StatusFor { get; set; }

        /// <summary>Which actions work now for one player. Without it, Available counts for all.</summary>
        public Func<string, IEnumerable<string>> AvailableFor { get; set; }

        /// <summary>False if the screen shows what only one of the players may know. Then nobody gets pictures.</summary>
        public bool Pictures { get; set; } = true;

        /// <summary>The game's name. Without it, the name of the program.</summary>
        public string Game { get; set; }

        public string Version { get; set; }

        /// <summary>What a player reads before the first move: the goal and the controls.</summary>
        public string About { get; set; }

        /// <summary>What a player can know now, in words. Never tell a secret here: the agent reads it.</summary>
        public Func<string> Text { get; set; }

        /// <summary>Whether the game goes on. Without it, it always does.</summary>
        public Func<GameStatus> Status { get; set; }

        /// <summary>Anything that you want to find in the report. The agent does not see it.</summary>
        public Func<IDictionary<string, object>> State { get; set; }

        /// <summary>Which actions work now, by name. Without it, all of them.</summary>
        public Func<IEnumerable<string>> Available { get; set; }

        /// <summary>Whether the agent also has a keyboard, a mouse and a gamepad. Without a choice: only if you name no actions.</summary>
        public bool? Controls { get; set; }

        /// <summary>
        /// Names an action. The function runs between two frames, on the main thread. If the action cannot be done, it throws
        /// Playtest.CannotDo("There is a wall.") before it changes anything.
        /// </summary>
        public GameAction Action(string name, string description, Action<Arguments> act, params Arg[] args)
        {
            foreach (GameAction other in Actions)
                if (other.Name == name) throw new ArgumentException("There are two actions with the name \"" + name + "\"");
            var action = new GameAction(name, description, act, args);
            Actions.Add(action);
            return action;
        }

        /// <summary>The same for an action that needs no arguments.</summary>
        public GameAction Action(string name, string description, Action act)
        {
            return Action(name, description, _ => act());
        }

        /// <summary>An action that presses keys of the game, so that you need not change any code: Keys("jump", "Jump", 0.1, "space").</summary>
        public GameAction Keys(string name, string description, double seconds, params string[] keys)
        {
            foreach (string key in keys)
                if (!VirtualInput.IsKey(key)) throw new ArgumentException("There is no key with the name \"" + key + "\"");
            return Action(name, description, _ => Press(seconds, keys));
        }

        /// <summary>The same for several players on one keyboard: the function says which keys belong to whom.</summary>
        public GameAction Keys(string name, string description, double seconds, Func<string, string[]> keysOf)
        {
            return Action(name, description, said => Press(seconds, keysOf(said.Player)));
        }

        /// <summary>Call this in an action to hold keys down for some seconds of game time.</summary>
        public void Press(double seconds, params string[] keys) { Timeline.Press(keys, seconds); }

        /// <summary>How to start again from the beginning. Without this, the program is ended and started again.</summary>
        public void OnReset(Action reset, Func<bool> done = null)
        {
            ResetGame = _ => reset();
            ResetDone = done;
            TakesSeed = false;
        }

        /// <summary>The same for a game that uses a seed, so that two playtests can be the same. The seed may be null.</summary>
        public void OnReset(Action<int?> reset, Func<bool> done = null)
        {
            ResetGame = reset;
            ResetDone = done;
            TakesSeed = true;
        }

        /// <summary>Tells every player what just happened, in one short sentence.</summary>
        public void Event(string sentence)
        {
            foreach (string name in Seats) EventFor(name, sentence);
        }

        /// <summary>Tells one player only.</summary>
        public void EventFor(string player, string sentence)
        {
            List<string> list = events[player];
            lock (list) list.Add(sentence);
        }

        /// <summary>Puts an error into the report. The agent does not see it. May be called from any thread.</summary>
        public void Problem(string problem)
        {
            if (string.IsNullOrEmpty(problem)) return;
            if (problem.Length > LongestProblem) problem = problem.Substring(0, LongestProblem) + " ...";
            lock (problems)
            {
                // An error in Update comes 60 times a second. Once is enough to read.
                int known = problems.IndexOf(problem);
                if (known >= 0)
                {
                    repeats[known]++;
                    return;
                }
                if (problems.Count > MostProblems) return;
                problems.Add(problems.Count < MostProblems ? problem : "There were more, which are left out here.");
                repeats.Add(0);
            }
        }

        /// <summary>
        /// For a game with a server and one program for each player: this program's player, such as "red". Null otherwise. The
        /// game can use it to join with that name by itself.
        /// </summary>
        public static string PlayerName { get { return Environment.GetEnvironmentVariable("PLAYTESTER_PLAYER"); } }

        /// <summary>The number of that player: 1, 2 and so on. 0 otherwise.</summary>
        public static int Seat
        {
            get { return int.TryParse(Environment.GetEnvironmentVariable("PLAYTESTER_SEAT"), out int number) ? number : 0; }
        }

        public static CannotDoException CannotDo(string sentence) { return new CannotDoException(sentence); }

        internal List<string> TakeEvents(string player) { return Take(events[player]); }

        internal List<string> TakeProblems()
        {
            lock (problems)
            {
                List<string> taken = Take(problems);
                for (int i = 0; i < taken.Count; i++)
                    if (repeats[i] > 0) taken[i] += "\n(" + (repeats[i] + 1) + " times)";
                repeats.Clear();
                return taken;
            }
        }

        static List<string> Take(List<string> list)
        {
            lock (list)
            {
                var taken = new List<string>(list);
                list.Clear();
                return taken;
            }
        }
    }
}
