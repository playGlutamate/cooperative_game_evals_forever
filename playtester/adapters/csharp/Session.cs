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
        GameAction action;                  // null while a reset runs
        Picture seen, sample;
        bool still, wasStill; // whether the picture has stopped to change, now and before the action
        double settled, nextSample, time, keepEvery, sinceKept;
        int frames, keep;
        bool greeted, looked, ended, closing;
        string available;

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
            frames++;
            bool handsDone = play.Timeline.Done;
            play.Timeline.Pass(seconds);
            if (handsDone) settled += seconds;
            else if (play.Timeline.Done && action != null && action.UntilRest) sample = Look();
            if (IsDone(handsDone)) Finish();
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

        bool IsDone(bool handsDone)
        {
            // The first frame shows what the action did, so there is always at least one.
            if (!handsDone || frames < 1) return false;
            Func<bool> done = action != null ? action.Done : play.ResetDone;
            double atLeast = action != null ? action.Seconds : ResetSeconds;
            double most = action != null ? action.MostSeconds : ResetLongest;
            const double little = 1e-6;
            if (done == null) return settled >= atLeast - little && (action == null || !action.UntilRest || Rests());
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
        bool Rests()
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
            if (engine.CanSee) can.AddRange(new[] { "screenshot", "frames" });
            if (play.State != null) can.Add("state");

            var described = new List<object>();
            foreach (GameAction one in actions) described.Add(one.Describe());
            var hello = new Dictionary<string, object>
            {
                { "op", "hello" }, { "protocol", "playtester/1" }, { "token", token }, { "game", play.Game ?? engine.GameName ?? "Game" },
                { "engine", engine.Name }, { "actions", described }, { "can", can },
            };
            string version = play.Version ?? engine.GameVersion;
            if (!string.IsNullOrEmpty(version)) hello["version"] = version;
            if (!string.IsNullOrEmpty(play.About)) hello["about"] = play.About;
            greeted = true;
            Send(hello);
        }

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
                    request = asked;
                    Answer(null);
                    return;
                case "act":
                    asked.TryGetValue("name", out object name);
                    asked.TryGetValue("arguments", out object arguments);
                    GameAction chosen = Find(name as string);
                    if (chosen == null) throw Playtest.CannotDo("There is no action " + Json.Write(name) + ".");
                    if (Status() != GameStatus.Playing) throw Playtest.CannotDo("The game has ended.");
                    List<string> now = AvailableNow();
                    if (now != null && !now.Contains(chosen.Name)) throw Playtest.CannotDo(chosen.Name + " does not work now.");
                    Arguments said = chosen.Check(arguments);
                    chosen.Do(said);
                    Begin(asked, chosen);
                    if (asked.TryGetValue("frames", out object wanted) && wanted is double number && engine.CanSee)
                        keep = (int)Math.Max(0, Math.Min(MostFrames, number));
                    return;
                case "reset":
                    if (play.ResetGame == null) throw Playtest.CannotDo("This game cannot start again by itself.");
                    asked.TryGetValue("seed", out object seed);
                    play.TakeEvents();
                    play.ResetGame(seed is double value ? (int?)(int)value : null);
                    available = null;
                    Begin(asked, null);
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

        void Begin(Dictionary<string, object> asked, GameAction chosen)
        {
            request = asked;
            action = chosen;
            settled = nextSample = sinceKept = 0;
            wasStill = still;
            sample = null;
            frames = keep = 0;
            keepEvery = 0;
            kept.Clear();
            sinceBusy.Restart();
            play.Timeline.Start();
        }

        void Finish()
        {
            if (play.Timeline.Used && !looked && play.Input.Reads == 0)
            {
                looked = true; // say it once
                play.Problem(engine.NobodyLooked);
            }
            play.Timeline.Used = false;
            seen = Look();
            var pictures = new List<string>();
            int count = Math.Min(keep, kept.Count);
            for (int i = 0; i < count; i++) AddPicture(pictures, kept[(int)((i + 0.5) * kept.Count / count)]);
            kept.Clear();
            Answer(keep > 0 ? pictures : null);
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

        void Answer(List<string> pictures)
        {
            var answer = new Dictionary<string, object>
            {
                { "id", request.TryGetValue("id", out object id) ? id : null }, { "ok", true },
                { "status", Status().ToString().ToLowerInvariant() }, { "time", Math.Round(time, 3) },
            };
            string text = Ask(play.Text);
            if (!string.IsNullOrEmpty(text)) answer["text"] = text;
            List<string> events = play.TakeEvents();
            if (events.Count > 0) answer["events"] = events;
            IDictionary<string, object> state = Ask(play.State);
            if (state != null) answer["state"] = state;
            List<string> now = AvailableNow();
            string names = now == null ? null : string.Join(",", now);
            if (names != available)
            {
                available = names;
                answer["actions"] = now;
            }
            if (request.TryGetValue("screenshot", out object wanted) && wanted is bool yes && yes && seen != null)
            {
                var one = new List<string>();
                AddPicture(one, seen);
                if (one.Count > 0) answer["screenshot"] = one[0];
            }
            if (pictures != null) answer["frames"] = pictures;
            List<string> problems = play.TakeProblems();
            if (problems.Count > 0) answer["problems"] = problems;
            request = null;
            Send(answer);
        }

        List<string> AvailableNow()
        {
            if (play.Available == null) return null;
            IEnumerable<string> names = Ask(play.Available);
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

        GameStatus Status()
        {
            GameStatus status = play.Status == null ? GameStatus.Playing : Ask(play.Status);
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
                Answer(null);
            }
            Dispose();
        }

        void End()
        {
            if (ended) return;
            ended = true;
            play.Timeline.Stop();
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
