// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;

namespace Playtester
{
    /// <summary>What an engine must be able to do. MonoGame and Unity each have one of these, and so can any other C# engine.</summary>
    public interface IEngine
    {
        /// <summary>Such as "unity 6000.0.23f1".</summary>
        string Name { get; }
        string GameName { get; }
        string GameVersion { get; }

        /// <summary>False if nothing is drawn, on a server without a screen for example.</summary>
        bool CanSee { get; }
        bool HasMouse { get; }
        bool HasPad { get; }

        /// <summary>False for a key that the engine has no name for. The names are those of the protocol.</summary>
        bool HasKey(string key);

        /// <summary>What to tell the game's maker if the agent pressed something and the game never looked. Null if unknown.</summary>
        string NobodyLooked { get; }

        /// <summary>The frame that has just been drawn, or null if it cannot be read.</summary>
        Picture Look();
        void Log(string message);
        void Quit();
    }

    /// <summary>
    /// The adapter without an engine. The engine calls FrameDone after each frame. While Waiting is true, the game must stand
    /// still and call Serve. All calls come from the main thread.
    /// </summary>
    public sealed class Session : IDisposable
    {
        const int MostFrames = 8, MostKept = 32;
        const double ResetSeconds = 0.1, ResetLongest = 60;
        const double LookEvery = 0.1, RestLongest = 3;
        static readonly TimeSpan BusyEvery = TimeSpan.FromSeconds(10);

        readonly Playtest play;
        readonly IEngine engine;
        readonly Connection line;
        readonly string token;
        readonly List<GameAction> actions = new List<GameAction>();
        readonly List<Picture> kept = new List<Picture>();
        readonly Stopwatch sinceBusy = new Stopwatch();

        Dictionary<string, object> request; // the one that is running
        readonly List<Move> moves = new List<Move>(); // what is going on: one, or one for each player who acts
        Picture seen, sample;
        bool still, wasStill; // whether the picture has stopped to change, now and before the action
        double nextSample, time, keepEvery, sinceKept;
        int keep;
        bool greeted, looked, ended, closing, together;
        readonly Dictionary<string, string> available = new Dictionary<string, string>();

        /// <summary>One action of one player, or a reset, while it runs.</summary>
        sealed class Move
        {
            public string Player;
            public GameAction Action; // null for a reset
            public Timeline Hands;
            public double Settled;    // game time since the hands were done
            public bool Done;
            public string Refusal;
        }

        /// <summary>Connects if the tester started this game. Otherwise the answer is null, and nothing at all happens.</summary>
        public static Session Start(Playtest play, IEngine engine)
        {
            string address = Environment.GetEnvironmentVariable("PLAYTESTER_ADDRESS");
            return string.IsNullOrEmpty(address)
                ? null
                : Start(play, engine, address, Environment.GetEnvironmentVariable("PLAYTESTER_TOKEN"));
        }

        /// <summary>The same with an address that comes from somewhere else. If nobody answers there, the game quits.</summary>
        public static Session Start(Playtest play, IEngine engine, string address, string token)
        {
            try
            {
                return new Session(play, engine, new Connection(address), token);
            }
            catch (IOException error)
            {
                engine.Log("playtester: " + error.Message);
                engine.Quit();
                return null;
            }
        }

        Session(Playtest play, IEngine engine, Connection line, string token)
        {
            this.play = play;
            this.engine = engine;
            this.line = line;
            this.token = token ?? "";
        }

        /// <summary>True while the game must stand still.</summary>
        public bool Waiting { get { return greeted && request == null && !ended; } }

        /// <summary>True when the tester has gone. The engine has been told to quit.</summary>
        public bool Ended { get { return ended; } }

        /// <summary>The last picture that was taken, or null.</summary>
        public Picture Seen { get { return seen; } }

        /// <summary>A frame has been drawn, in which this much game time passed.</summary>
        public void FrameDone(double seconds)
        {
            if (ended) return;
            play.Input.NextFrame();
            if (!greeted)
            {
                seen = Look();
                Greet();
                return;
            }
            if (line.Ended)
            {
                End();
                return;
            }
            if (request == null) return;
            time += seconds;
            bool allDone = true;
            foreach (Move move in moves)
            {
                bool handsDone = move.Hands.Done;
                move.Hands.Pass(seconds);
                if (handsDone) move.Settled += seconds;
                else if (move.Hands.Done && UntilRest(move)) sample = Look();
                move.Done = move.Done || (handsDone && IsDone(move));
                allDone &= move.Done;
            }
            if (allDone) Finish();
            else
            {
                Keep(seconds);
                if (sinceBusy.Elapsed > BusyEvery)
                {
                    Send(new Dictionary<string, object> { { "id", request["id"] }, { "busy", true } });
                    sinceBusy.Restart();
                }
            }
        }

        // While somebody else moves, nobody waits for a picture that rests.
        bool UntilRest(Move move) { return move.Action != null && move.Action.UntilRest && moves.Count == 1; }

        // It is asked after a frame, so what the action did has been drawn at least once.
        bool IsDone(Move move)
        {
            GameAction action = move.Action;
            double settled = move.Settled;
            Func<bool> done = action != null ? action.Done : play.ResetDone;
            double atLeast = action != null ? action.Seconds : ResetSeconds;
            double most = action != null ? action.MostSeconds : ResetLongest;
            const double little = 1e-6;
            if (done == null) return settled >= atLeast - little && (!UntilRest(move) || Rests(settled));
            if (settled < atLeast - little) return false;
            if (settled >= most - little) return true;
            try
            {
                return done();
            }
            catch (Exception error)
            {
                play.Problem(error.ToString());
                return true;
            }
        }

        // After a control, a game that was at rest goes on until nothing moves any more. So a move in a game with turns is
        // seen when it is finished. A game that never rests loses no time.
        bool Rests(double settled)
        {
            if (settled < nextSample - 1e-6) return false;
            nextSample = settled + LookEvery;
            Picture before = sample;
            sample = Look();
            still = before != null && sample != null && before.SameAs(sample);
            return !wasStill || still || sample == null || settled >= RestLongest;
        }

        // Keeps pictures at even distances. When there are too many, it drops every second one and doubles the distance.
        void Keep(double seconds)
        {
            if (keep == 0) return;
            sinceKept += seconds;
            if (sinceKept < keepEvery - 1e-6) return;
            sinceKept = 0;
            Picture picture = Look();
            if (picture == null) return;
            kept.Add(picture.Fit());
            if (kept.Count < MostKept) return;
            for (int i = kept.Count - 2; i >= 0; i -= 2) kept.RemoveAt(i);
            keepEvery *= 2;
        }

        Picture Look()
        {
            if (!engine.CanSee) return null;
            try
            {
                return engine.Look();
            }
            catch (Exception error)
            {
                play.Problem("The picture could not be taken: " + error);
                return null;
            }
        }

        void Greet()
        {
            bool controls = play.Controls ?? play.Actions.Count == 0;
            actions.AddRange(play.Actions);
            if (controls)
                foreach (GameAction control in Controls.Make(play, () => seen, engine))
                    if (Find(control.Name) == null) actions.Add(control); // the game's own action with this name wins

            var can = new List<string>();
            if (play.ResetGame != null) can.Add("reset");
            if (play.ResetGame != null && play.TakesSeed) can.Add("seed");
            if (engine.CanSee && play.Pictures) can.AddRange(new[] { "screenshot", "frames" });
            if (play.State != null) can.Add("state");
            if (HasPlayers && play.Turn == null) can.Add("together");

            var described = new List<object>();
            foreach (GameAction one in actions) described.Add(one.Describe());
            var hello = new Dictionary<string, object>
            {
                { "op", "hello" }, { "protocol", "playtester/1" }, { "token", token }, { "game", play.Game ?? engine.GameName ?? "Game" },
                { "engine", engine.Name }, { "actions", described }, { "can", can },
            };
            if (HasPlayers) hello["players"] = play.Seats;
            string version = play.Version ?? engine.GameVersion;
            if (!string.IsNullOrEmpty(version)) hello["version"] = version;
            if (!string.IsNullOrEmpty(play.About)) hello["about"] = play.About;
            greeted = true;
            Send(hello);
        }

        bool HasPlayers { get { return play.Seats[0].Length > 0; } }

        GameAction Find(string name)
        {
            foreach (GameAction one in actions)
                if (one.Name == name) return one;
            return null;
        }

        /// <summary>Handles the next request if one comes within the time. A negative time waits as long as it takes.</summary>
        public void Serve(int milliseconds)
        {
            if (!Waiting) return;
            string message = line.Take(milliseconds);
            if (message == null)
            {
                if (line.Ended) End();
                return;
            }
            Dictionary<string, object> asked;
            try
            {
                asked = Json.Read(message) as Dictionary<string, object>;
            }
            catch (JsonException error)
            {
                engine.Log("playtester: " + error.Message);
                asked = null;
            }
            if (asked == null)
            {
                Refuse(null, "This is not a request.");
                return;
            }
            asked.TryGetValue("id", out object id);
            try
            {
                Handle(asked, id);
            }
            catch (CannotDoException error)
            {
                Refuse(id, error.Message);
            }
            catch (Exception error)
            {
                // The game's own code failed. It may have done half of what it should, but the player can go on.
                play.Problem(error.ToString());
                Refuse(id, "Something went wrong in the game.");
            }
        }

        void Refuse(object id, string why)
        {
            foreach (Move move in moves) move.Hands.Stop();
            moves.Clear();
            play.Timeline.Stop();
            request = null;
            var answer = new Dictionary<string, object> { { "id", id }, { "ok", false }, { "error", why } };
            List<string> problems = play.TakeProblems();
            if (problems.Count > 0) answer["problems"] = problems;
            Send(answer);
        }

        void Handle(Dictionary<string, object> asked, object id)
        {
            asked.TryGetValue("op", out object op);
            switch (op as string)
            {
                case "observe":
                    string asks = Player(asked);
                    request = asked;
                    Answer(asks, null);
                    return;
                case "act":
                    if (asked.TryGetValue("together", out object all) && all != null) StartTogether(asked, all);
                    else
                    {
                        Move move = Prepare(Player(asked), asked);
                        Begin(asked, false, move);
                    }
                    if (asked.TryGetValue("frames", out object wanted) && wanted is double number && engine.CanSee && play.Pictures)
                        keep = (int)Math.Max(0, Math.Min(MostFrames, number));
                    return;
                case "reset":
                    if (play.ResetGame == null) throw Playtest.CannotDo("This game cannot start again by itself.");
                    asked.TryGetValue("seed", out object seed);
                    foreach (string player in play.Seats) play.TakeEvents(player);
                    play.ResetGame(seed is double value ? (int?)(int)value : null);
                    available.Clear();
                    play.Timeline = new Timeline(play.Input);
                    Begin(asked, false, new Move { Player = play.Seats[0], Hands = play.Timeline });
                    time = 0;
                    return;
                case "refused":
                    asked.TryGetValue("error", out object why);
                    engine.Log("playtester: the tester does not accept this game: " + why);
                    End();
                    return;
                case "quit":
                    Send(new Dictionary<string, object> { { "id", id }, { "ok", true } });
                    End();
                    return;
                default:
                    throw Playtest.CannotDo("There is no op " + Json.Write(op) + ".");
            }
        }

        string Player(Dictionary<string, object> asked)
        {
            if (!HasPlayers) return "";
            asked.TryGetValue("player", out object name);
            if (Array.IndexOf(play.Seats, name) >= 0) return (string)name;
            throw Playtest.CannotDo("There is no player " + Json.Write(name) + ". There are: " + string.Join(", ", play.Seats) + ".");
        }

        // Checks one action and lets the game begin it. No time passes yet.
        Move Prepare(string player, Dictionary<string, object> asked)
        {
            asked.TryGetValue("name", out object name);
            asked.TryGetValue("arguments", out object arguments);
            GameAction chosen = Find(name as string);
            if (chosen == null) throw Playtest.CannotDo("There is no action " + Json.Write(name) + ".");
            if (Status(player) != GameStatus.Playing) throw Playtest.CannotDo("The game has ended.");
            List<string> turn = Turn();
            if (turn != null && !turn.Contains(player)) throw Playtest.CannotDo("It is not your turn.");
            List<string> now = AvailableNow(player);
            if (now != null && !now.Contains(chosen.Name)) throw Playtest.CannotDo(chosen.Name + " does not work now.");
            Arguments said = chosen.Check(arguments);
            said.Player = HasPlayers ? player : null;
            var move = new Move { Player = player, Action = chosen, Hands = new Timeline(play.Input) };
            play.Timeline = move.Hands;
            chosen.Do(said);
            return move;
        }

        // Everybody begins at the same moment. If one of them cannot, the others still do.
        void StartTogether(Dictionary<string, object> asked, object all)
        {
            if (!HasPlayers || play.Turn != null) throw Playtest.CannotDo("This game has no actions together.");
            if (!(all is Dictionary<string, object> each) || each.Count == 0)
                throw Playtest.CannotDo("together must name an action for at least one player.");
            foreach (string player in each.Keys)
                if (Array.IndexOf(play.Seats, player) < 0) throw Playtest.CannotDo("There is no player " + Json.Write(player) + ".");
            var begun = new List<Move>();
            foreach (KeyValuePair<string, object> one in each)
            {
                string why;
                try
                {
                    begun.Add(Prepare(one.Key, one.Value as Dictionary<string, object> ?? new Dictionary<string, object>()));
                    continue;
                }
                catch (CannotDoException error)
                {
                    why = error.Message;
                }
                catch (Exception error)
                {
                    play.Problem(error.ToString());
                    why = "Something went wrong in the game.";
                }
                play.Timeline.Stop();
                begun.Add(new Move { Player = one.Key, Hands = new Timeline(play.Input), Refusal = why, Done = true });
            }
            Begin(asked, true, begun.ToArray());
            // If nobody could do anything, no time passes.
            if (begun.TrueForAll(move => move.Done)) Finish();
        }

        void Begin(Dictionary<string, object> asked, bool isTogether, params Move[] begun)
        {
            request = asked;
            together = isTogether;
            moves.Clear();
            moves.AddRange(begun);
            nextSample = sinceKept = 0;
            wasStill = still;
            sample = null;
            keep = 0;
            keepEvery = 0;
            kept.Clear();
            sinceBusy.Restart();
            foreach (Move move in moves) move.Hands.Start();
        }

        void Finish()
        {
            bool used = moves.Exists(move => move.Hands.Used);
            if (used && !looked && play.Input.Reads == 0)
            {
                looked = true; // say it once
                play.Problem(engine.NobodyLooked);
            }
            if (play.Input.Reads > 0) looked = true;
            if (moves.Exists(move => move.Refusal == null)) seen = Look();
            var pictures = new List<string>();
            int count = Math.Min(keep, kept.Count);
            for (int i = 0; i < count; i++) AddPicture(pictures, kept[(int)((i + 0.5) * kept.Count / count)]);
            kept.Clear();
            if (together) AnswerTogether(keep > 0 ? pictures : null);
            else Answer(moves[0].Player, keep > 0 ? pictures : null);
        }

        void AnswerTogether(List<string> pictures)
        {
            var players = new Dictionary<string, object>();
            string picture = Screenshot();
            foreach (Move move in moves)
                players[move.Player] = move.Refusal == null
                    ? Observe(move.Player, picture, pictures)
                    : new Dictionary<string, object> { { "ok", false }, { "error", move.Refusal } };
            var answer = new Dictionary<string, object> { { "id", Id() }, { "ok", true }, { "players", players } };
            List<string> problems = play.TakeProblems();
            if (problems.Count > 0) answer["problems"] = problems;
            moves.Clear();
            request = null;
            Send(answer);
        }

        object Id() { return request.TryGetValue("id", out object id) ? id : null; }

        string Screenshot()
        {
            if (!request.TryGetValue("screenshot", out object wanted) || !(wanted is bool yes) || !yes || seen == null || !play.Pictures)
                return null;
            var one = new List<string>();
            AddPicture(one, seen);
            return one.Count > 0 ? one[0] : null;
        }

        void AddPicture(List<string> list, Picture picture)
        {
            try
            {
                list.Add(Convert.ToBase64String(picture.Fit().ToPng()));
            }
            catch (Exception error)
            {
                play.Problem("The picture could not be written: " + error);
            }
        }

        void Answer(string player, List<string> pictures)
        {
            Dictionary<string, object> answer = Observe(player, Screenshot(), pictures);
            answer["id"] = Id();
            List<string> problems = play.TakeProblems();
            if (problems.Count > 0) answer["problems"] = problems;
            moves.Clear();
            request = null;
            Send(answer);
        }

        /// <summary>What one player sees now.</summary>
        Dictionary<string, object> Observe(string player, string picture, List<string> pictures)
        {
            var seenNow = new Dictionary<string, object>
            {
                { "ok", true }, { "status", Status(player).ToString().ToLowerInvariant() }, { "time", Math.Round(time, 3) },
            };
            string text = play.TextFor != null ? Ask(() => play.TextFor(player)) : Ask(play.Text);
            if (!string.IsNullOrEmpty(text)) seenNow["text"] = text;
            List<string> events = play.TakeEvents(player);
            if (events.Count > 0) seenNow["events"] = events;
            IDictionary<string, object> state = Ask(play.State);
            if (state != null) seenNow["state"] = state;
            List<string> turn = Turn();
            if (turn != null) seenNow["turn"] = turn;
            List<string> now = AvailableNow(player);
            string names = now == null ? null : string.Join(",", now);
            available.TryGetValue(player, out string before);
            if (names != before)
            {
                available[player] = names;
                seenNow["actions"] = now;
            }
            if (picture != null) seenNow["screenshot"] = picture;
            if (pictures != null) seenNow["frames"] = pictures;
            return seenNow;
        }

        List<string> Turn()
        {
            IEnumerable<string> names = Ask(play.Turn);
            return names == null ? null : new List<string>(names);
        }

        List<string> AvailableNow(string player)
        {
            if (play.Available == null && play.AvailableFor == null) return null;
            IEnumerable<string> names = play.AvailableFor != null ? Ask(() => play.AvailableFor(player)) : Ask(play.Available);
            var now = new List<string>();
            foreach (GameAction one in actions)
            {
                bool listed = names == null || !play.Actions.Contains(one);
                if (!listed)
                    foreach (string name in names) listed |= name == one.Name;
                if (listed) now.Add(one.Name);
            }
            return now;
        }

        GameStatus Status(string player)
        {
            GameStatus status = play.StatusFor != null ? Ask(() => play.StatusFor(player)) : play.Status != null ? Ask(play.Status) : GameStatus.Playing;
            return closing && status == GameStatus.Playing ? GameStatus.Over : status;
        }

        // The game's own functions may fail, while a level is loading for example. The report says so, and the playtest goes on.
        T Ask<T>(Func<T> question)
        {
            if (question == null) return default;
            try
            {
                return question();
            }
            catch (Exception error)
            {
                play.Problem(error.ToString());
                return default;
            }
        }

        void Send(Dictionary<string, object> message)
        {
            string text;
            try
            {
                text = Json.Write(message);
            }
            catch (JsonException error)
            {
                play.Problem("The state cannot be written as JSON: " + error.Message);
                message.Remove("state");
                if (message.TryGetValue("players", out object each) && each is Dictionary<string, object> players)
                    foreach (object one in players.Values) ((Dictionary<string, object>)one).Remove("state");
                text = Json.Write(message);
            }
            line.Send(text);
        }

        /// <summary>
        /// The game closes by itself, because the player chose "Quit" for example. The player gets an answer that says so,
        /// instead of what would look like a crash.
        /// </summary>
        public void GameCloses()
        {
            if (ended) return;
            if (request != null)
            {
                play.Event("The game was closed.");
                closing = true;
                if (together) AnswerTogether(null);
                else Answer(moves[0].Player, null);
            }
            Dispose();
        }

        void End()
        {
            if (ended) return;
            ended = true;
            line.Dispose();
            engine.Quit();
        }

        /// <summary>Hangs up without telling the engine to quit.</summary>
        public void Dispose()
        {
            ended = true;
            line.Dispose();
        }
    }
}
