// A walker on a line, 60 frames a second, without an engine. The first argument chooses what it offers.
using System;
using System.Collections.Generic;
using System.Linq;
using Playtester;

sealed class Bench : IEngine
{
    const int Width = 1600, Height = 900;
    public readonly Playtest Play = new Playtest();
    readonly bool blind, deaf;
    double x = 100, clock;
    int clicks, jumps, frames, typed;
    string text = "";
    bool walking, leaving;
    double goal;

    Bench(string way)
    {
        blind = way == "blind";
        deaf = way == "deaf";
        if (way == "duo" || way == "turns") Two(way == "turns");
        if (way != "walker") return;
        Play.Game = "Walker";
        Play.About = "Walk to 400.";
        Play.Text = () => "You stand at " + Math.Round(x) + ". \u00fc \U0001F331";
        Play.Status = () => x >= 400 ? GameStatus.Won : x < 0 ? GameStatus.Lost : GameStatus.Playing;
        Play.State = () => new Dictionary<string, object> { ["x"] = x, ["not_a_number"] = double.NaN, ["list"] = new[] { 1, 2 } };
        Play.Available = () => x > 150 ? new[] { "walk", "break_it", "jump", "leave" } : new[] { "walk", "rest", "break_it", "sulk", "jump", "leave" };
        Play.OnReset(seed => { x = seed ?? 100; walking = false; Play.Event("a new day"); });
        Play.Action("walk", "Walk to a place", said =>
        {
            if (said.Whole("by") == 13) throw Playtest.CannotDo("There is a wall.");
            goal = x + said.Whole("by") * (said.Text("direction") == "left" ? -1 : 1);
            walking = true;
        }, Arg.Choice("direction", "Where to", "left", "right"), Arg.Whole("by", "How far", 1, 500)).Until(() => !walking);
        Play.Action("rest", "Rest a second", () => { }).Lasts(1);
        Play.Action("break_it", "An error in the game", () => throw new InvalidOperationException("a broken wheel"));
        Play.Action("sulk", "Never ends", () => { }).Until(() => false, 2);
        Play.Action("leave", "Quit the game", () => leaving = true);
        Play.Keys("jump", "Jump", 0.2, "space");
    }

    readonly Dictionary<string, double> places = new() { ["red"] = 0, ["blue"] = 0 };
    string next = "red";

    // Two on one keyboard: red has d, blue has right, and both have space.
    void Two(bool turns)
    {
        Play.Game = "Duo";
        Play.Players("red", "blue");
        Play.TextFor = who => "You are " + who + " at " + Math.Round(places[who]) + ".";
        Play.StatusFor = who => places.Values.Max() < 100 ? GameStatus.Playing : places[who] >= 100 ? GameStatus.Won : GameStatus.Lost;
        Play.State = () => new Dictionary<string, object> { ["red"] = places["red"], ["blue"] = places["blue"], ["clock"] = clock, ["jumps"] = jumps };
        Play.AvailableFor = who => who == "red" ? new[] { "run", "both", "rest", "paint" } : new[] { "run", "both", "rest" };
        Play.Keys("both", "Hold the key that both have", 0.2, "space");
        Play.Keys("run", "Run", 0.5, who => new[] { who == "red" ? "d" : "right" }).Lasts(0);
        Play.Action("rest", "Rest a second", () => { }).Lasts(1);
        Play.Action("paint", "Only red can", said => Play.EventFor("blue", said.Player + " paints"));
        if (!turns) return;
        Play.Turn = () => new[] { next };
        Play.Action("move", "One step", said => { places[said.Player] += 10; next = next == "red" ? "blue" : "red"; });
        Play.AvailableFor = null;
    }

    void Update(double seconds)
    {
        clock += seconds;
        frames++;
        if (deaf) return;
        VirtualInput input = Play.Input;
        if (input.Key("right")) x += 100 * seconds;
        if (input.KeyPressed("space")) jumps++;
        if (input.Key("d")) places["red"] += 100 * seconds;
        if (input.Key("right")) places["blue"] += 100 * seconds;
        if (input.MousePressed("left")) clicks++;
        if (input.Typed != "") { text += input.Typed; typed++; }
        if (walking)
        {
            x += Math.Sign(goal - x) * Math.Min(300 * seconds, Math.Abs(goal - x));
            walking = x != goal;
        }
    }

    string About()
    {
        VirtualInput i = Play.Input;
        return Json.Write(new Dictionary<string, object>
        {
            ["x"] = Math.Round(x, 2), ["clicks"] = clicks, ["jumps"] = jumps, ["frames"] = frames, ["clock"] = Math.Round(clock, 3),
            ["mouse"] = new[] { i.MouseX, i.MouseY }, ["down"] = i.TotalDown, ["right"] = i.TotalRight, ["text"] = text,
            ["held"] = i.Keys.ToArray(), ["typed"] = typed,
        });
    }

    public string Name => "bench 1";
    public string GameName => "Bench";
    public string GameVersion => "0.1";
    public bool CanSee => !blind;
    public bool HasMouse => true;
    public bool HasKey(string key) => key != "~";
    public bool HasPad => true;
    public string NobodyLooked => "The game never looked at the keyboard.";
    public void Log(string message) => Console.Error.WriteLine(message);
    public void Quit() { }

    public Picture Look()
    {
        var rgba = new byte[Width * Height * 4];
        for (int row = 0; row < Height; row++)
            for (int column = 0; column < Width; column++)
            {
                int at = (row * Width + column) * 4;
                bool walker = Math.Abs(column - x) < 20;
                rgba[at] = (byte)(walker ? 255 : row * 255 / Height);
                rgba[at + 1] = (byte)(walker ? 0 : column & 255);
                rgba[at + 2] = 40;
            }
        return Picture.FromRgba(Width, Height, rgba);
    }

    static int Main(string[] arguments)
    {
        var game = new Bench(arguments.Length > 0 ? arguments[0] : "");
        if (arguments.Length == 0 || arguments[0] is "blind" or "deaf" or "plain") game.Play.Text = game.About;
        Session? session = Session.Start(game.Play, game);
        if (session == null) { Console.WriteLine("not playtested"); return 0; }
        const double step = 1.0 / 60;
        while (!session.Ended)
        {
            game.Update(step);
            if (game.leaving)
            {
                session.GameCloses();
                return 0;
            }
            session.FrameDone(step);
            while (session.Waiting) session.Serve(-1);
        }
        return 0;
    }
}
