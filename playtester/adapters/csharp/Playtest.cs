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
        internal readonly Timeline Timeline;
        internal Action<int?> ResetGame;
        internal bool TakesSeed;
        internal Func<bool> ResetDone;
        readonly List<string> events = new List<string>();
        readonly List<string> problems = new List<string>();

        public Playtest() { Timeline = new Timeline(Input); }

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

        /// <summary>Tells the player what just happened, in one short sentence.</summary>
        public void Event(string sentence)
        {
            lock (events) events.Add(sentence);
        }

        /// <summary>Puts an error into the report. The agent does not see it. May be called from any thread.</summary>
        public void Problem(string problem)
        {
            if (string.IsNullOrEmpty(problem)) return;
            if (problem.Length > LongestProblem) problem = problem.Substring(0, LongestProblem) + " ...";
            lock (problems)
            {
                if (problems.Count < MostProblems) problems.Add(problem);
                else if (problems.Count == MostProblems) problems.Add("There were more, which are left out here.");
            }
        }

        public static CannotDoException CannotDo(string sentence) { return new CannotDoException(sentence); }

        internal List<string> TakeEvents() { return Take(events); }
        internal List<string> TakeProblems() { return Take(problems); }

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
