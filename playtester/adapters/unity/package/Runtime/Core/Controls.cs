// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;

namespace Playtester
{
    /// <summary>What the hands of one player do over the next frames: press, hold for a while, release.</summary>
    internal sealed class Timeline
    {
        struct Step
        {
            public Action Do;
            public double Seconds;
        }

        readonly VirtualInput input;
        readonly List<string> held = new List<string>();
        readonly Queue<Step> steps = new Queue<Step>();
        double left;
        bool running;

        /// <summary>True if keys, buttons or the mouse were used since Stop or the last look at this.</summary>
        public bool Used;

        public Timeline(VirtualInput input) { this.input = input; }

        public bool Done { get { return !running && steps.Count == 0; } }

        /// <summary>Does this, then lets at least one frame and this much game time pass.</summary>
        public void Add(double seconds, Action act) { steps.Enqueue(new Step { Do = act, Seconds = seconds }); }

        /// <summary>Between two frames: does what is due now, for the frame that comes next.</summary>
        public void Start()
        {
            if (running || steps.Count == 0) return;
            Step step = steps.Dequeue();
            step.Do();
            left = step.Seconds;
            running = true;
        }

        public void Pass(double seconds)
        {
            if (!running) return;
            left -= seconds;
            if (left <= 1e-6) running = false;
            Start();
        }

        public void Stop()
        {
            steps.Clear();
            running = false;
            Used = false;
            Release();
        }

        public void Hold(IEnumerable<string> keys)
        {
            foreach (string key in keys)
            {
                if (held.Contains(key)) continue;
                held.Add(key);
                input.HoldKeys(new[] { key });
            }
        }

        public void Release()
        {
            input.ReleaseKeys(held);
            held.Clear();
            input.ReleaseButtons();
        }

        public void Press(IList<string> keys, double seconds)
        {
            Used = true;
            Add(seconds, () => Hold(keys));
            Add(0, Release);
        }
    }

    /// <summary>The controls that fit every game, with the names that the protocol gives them.</summary>
    internal static class Controls
    {
        const double Tap = 0.1, Most = 10;

        /// <summary>What a player needs to know about the time after a key is released.</summary>
        const string After = " You see the result 0.1 seconds later, or when all has come to rest.";

        public static List<GameAction> Make(Playtest play, Func<Picture> seen, IEngine engine)
        {
            VirtualInput input = play.Input;
            var list = new List<GameAction>();

            void Offer(string name, string description, Action<Arguments, Timeline> act, params Arg[] args)
            {
                bool wait = name == "wait";
                Action<Arguments> begin = said =>
                {
                    Timeline time = play.Timeline; // of the player who acts
                    act(said, time);
                    time.Used |= !wait;
                };
                GameAction action = new GameAction(name, description, begin, args).Lasts(wait ? 0 : Tap);
                action.UntilRest = !wait;
                list.Add(action);
            }

            Arg Seconds(string what) { return Arg.Number("seconds", what, 0, Most).Optional(); }
            Arg X(string name = "x") { return Arg.Number(name, "Pixels from the left side of the picture", 0); }
            Arg Y(string name = "y") { return Arg.Number(name, "Pixels from the top of the picture", 0); }
            Arg Button() { return Arg.Choice("button", null, VirtualInput.MouseButtons).Optional(); }
            Dictionary<string, object> Texts(string[] choices)
            {
                var schema = new Dictionary<string, object> { { "type", "string" } };
                if (choices != null) schema["enum"] = choices;
                return schema;
            }
            Arg Stick(string name) =>
                Arg.List(name, "The " + name + " stick: [x, y] from -1 to 1. Right and up are positive",
                    new Dictionary<string, object> { { "type", "number" }, { "minimum", -1 }, { "maximum", 1 } }).Optional();

            void Move(float[] place) { input.MoveMouse(place[0], place[1]); }

            Offer("press", "Hold keys down together, then release them." + After, (said, time) =>
            {
                var keys = new List<string>();
                foreach (object key in said.List("keys"))
                {
                    if (!(key is string name) || !VirtualInput.IsKey(name) || !engine.HasKey(name))
                        throw Playtest.CannotDo("There is no key " + Json.Write(key) + ". Keys are a to z, 0 to 9, other printed "
                                                + "characters, and: " + string.Join(", ", VirtualInput.NamedKeys) + ".");
                    keys.Add(name);
                }
                if (keys.Count == 0) throw Playtest.CannotDo("press needs at least one key.");
                time.Press(keys, said.Number("seconds", Tap));
            }, Arg.List("keys", "Such as [\"space\"] or [\"shift\", \"right\"]", Texts(null)),
                Seconds("How long they are held. 0.1 if left out"));

            if (engine.HasMouse && seen() != null)
            {
                Offer("click", "Click at a place in the last picture." + After, (said, time) =>
                {
                    float[] place = Place(seen(), said, "x", "y");
                    string button = said.Text("button", "left");
                    double seconds = said.Number("seconds", Tap);
                    time.Add(0, () => Move(place));
                    time.Add(seconds, () => input.HoldMouse(button));
                    time.Add(0, time.Release);
                    if (!said.Flag("double")) return;
                    time.Add(seconds, () => input.HoldMouse(button));
                    time.Add(0, time.Release);
                }, X(), Y(), Button(), Arg.Flag("double", "Click twice").Optional(),
                    Seconds("How long the button is held. 0.1 if left out"));

                Offer("move_mouse", "Move the mouse to a place in the last picture, without a click." + After, (said, time) =>
                {
                    float[] place = Place(seen(), said, "x", "y");
                    time.Add(0, () => Move(place));
                }, X(), Y());

                Offer("look", "Move the mouse by some pixels from where it is, to look around in a game that catches the mouse." + After,
                    (said, time) =>
                    {
                        float right = (float)said.Number("right"), down = (float)said.Number("down");
                        const int parts = 6;
                        for (int i = 0; i < parts; i++)
                            time.Add(0, () => input.MoveMouse(input.MouseX + right / parts, input.MouseY + down / parts));
                    }, Arg.Number("right", "Negative is left", -5000, 5000).Optional(),
                    Arg.Number("down", "Negative is up", -5000, 5000).Optional());

                Offer("drag", "Press a mouse button at one place, move to another, and release it there." + After, (said, time) =>
                {
                    float[] from = Place(seen(), said, "x", "y"), to = Place(seen(), said, "to_x", "to_y");
                    string button = said.Text("button", "left");
                    const int parts = 10;
                    double part = said.Number("seconds", 0.3) / parts;
                    time.Add(0, () => Move(from));
                    time.Add(0, () => input.HoldMouse(button));
                    for (int i = 1; i <= parts; i++)
                    {
                        float share = (float)i / parts;
                        var place = new[] { from[0] + (to[0] - from[0]) * share, from[1] + (to[1] - from[1]) * share };
                        time.Add(part, () => Move(place));
                    }
                    time.Add(0, time.Release);
                }, X(), Y(), X("to_x"), Y("to_y"), Button(), Seconds("How long the movement takes. 0.3 if left out"));

                Offer("scroll", "Turn the mouse wheel at a place in the last picture." + After, (said, time) =>
                {
                    float[] place = Place(seen(), said, "x", "y");
                    int down = said.Whole("down"), right = said.Whole("right");
                    if (down == 0 && right == 0) throw Playtest.CannotDo("scroll needs down or right.");
                    time.Add(0, () => Move(place));
                    for (int i = 0; i < Math.Max(Math.Abs(down), Math.Abs(right)); i++)
                    {
                        int notch = i;
                        time.Add(0, () => input.Scroll(notch < Math.Abs(down) ? Math.Sign(down) : 0,
                            notch < Math.Abs(right) ? Math.Sign(right) : 0));
                    }
                }, X(), Y(), Arg.Whole("down", "Notches. Negative is up", -50, 50).Optional(),
                    Arg.Whole("right", "Notches. Negative is left", -50, 50).Optional());
            }

            Offer("type_text", "Type into the text field that is active in the game." + After, (said, time) =>
            {
                string text = said.Text("text");
                for (int i = 0; i < text.Length; i++)
                {
                    string letter = char.IsHighSurrogate(text[i]) && i + 1 < text.Length ? text.Substring(i++, 2) : text.Substring(i, 1);
                    List<string> keys = KeysFor(letter, engine);
                    // Like a real keyboard: the key goes down and the letter arrives in the same frame.
                    time.Add(0, () =>
                    {
                        time.Hold(keys);
                        input.Type(letter);
                    });
                    time.Add(0, time.Release);
                }
            }, Arg.Text("text"));

            if (engine.HasPad)
                Offer("gamepad", "Hold buttons and sticks of a gamepad together, then release them." + After, (said, time) =>
                {
                    var buttons = new List<string>();
                    foreach (object button in said.List("buttons"))
                    {
                        if (!(button is string name) || Array.IndexOf(VirtualInput.PadButtons, name) < 0)
                            throw Playtest.CannotDo("There is no gamepad button " + Json.Write(button) + ". There are: "
                                                    + string.Join(", ", VirtualInput.PadButtons) + ".");
                        buttons.Add(name);
                    }
                    float[] left = StickPlace(said, "left"), right = StickPlace(said, "right");
                    if (buttons.Count == 0 && !said.Has("left") && !said.Has("right"))
                        throw Playtest.CannotDo("gamepad needs buttons, left or right.");
                    time.Add(said.Number("seconds", Tap), () => input.HoldPad(buttons, left[0], left[1], right[0], right[1]));
                    time.Add(0, time.Release);
                }, Arg.List("buttons", null, Texts(VirtualInput.PadButtons)).Optional(), Stick("left"), Stick("right"),
                    Seconds("How long they are held. 0.1 if left out"));

            Offer("wait", "Let game time pass and do nothing.", (said, time) => time.Add(said.Number("seconds"), () => { }),
                Arg.Number("seconds", null, 0, Most));
            return list;
        }

        static List<string> KeysFor(string letter, IEngine engine)
        {
            string low = letter == " " ? "space" : letter == "\n" ? "enter" : letter == "\t" ? "tab" : letter.ToLowerInvariant();
            var keys = new List<string>();
            if (!VirtualInput.IsKey(low) || !engine.HasKey(low)) return keys;
            keys.Add(low);
            if (letter.Length == 1 && letter[0] >= 'A' && letter[0] <= 'Z') keys.Add("shift");
            return keys;
        }

        static float[] StickPlace(Arguments said, string name)
        {
            if (!said.Has(name)) return new float[2];
            List<object> list = said.List(name);
            if (list.Count != 2 || !(list[0] is double x) || !(list[1] is double y) || Math.Abs(x) > 1 || Math.Abs(y) > 1)
                throw Playtest.CannotDo(name + " must be [x, y], each from -1 to 1.");
            return new[] { (float)x, (float)y };
        }

        // The player points at the picture as it was sent, which may be smaller than the game's window.
        static float[] Place(Picture seen, Arguments said, string x, string y)
        {
            if (seen == null) throw Playtest.CannotDo("There is no picture to point at.");
            double scale = Math.Min(1, (double)Picture.LongestSide / Math.Max(seen.Width, seen.Height));
            int width = Math.Max(1, (int)(seen.Width * scale)), height = Math.Max(1, (int)(seen.Height * scale));
            double across = said.Number(x), down = said.Number(y);
            if (across >= width || down >= height)
                throw Playtest.CannotDo("The picture is " + width + " pixels wide and " + height + " high. That place is outside it.");
            if (scale >= 1) return new[] { (float)across, (float)down };
            return new[] { (float)((across + 0.5) * seen.Width / width), (float)((down + 0.5) * seen.Height / height) };
        }
    }
}
