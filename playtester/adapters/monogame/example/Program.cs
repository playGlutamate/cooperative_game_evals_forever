using System;
using System.Collections.Generic;
using System.Linq;
using Fireflies;
using Playtester;

// Fireflies           for one player
// Fireflies --co-op   two on one keyboard, who win together
// Fireflies --race    two on one keyboard, and whoever catches more wins
bool race = args.Contains("--race");
int players = race || args.Contains("--co-op") ? 2 : 1;
using var game = new FirefliesGame(players, race);

// Without an agent this is the same as game.Run().
MonoGamePlaytest.Run(game, play =>
{
    string goal = race ? "Two of you race: whoever has caught more fireflies in the end wins."
        : players == 2 ? "Two of you play together: catch every firefly before the sun rises, and both win. There is little time, so share the work."
        : "Catch every firefly in your lantern before the sun rises.";
    play.About = "It is night in the garden. " + goal + " Mud is slow. Shine, and near fireflies come to you, but the oil runs down.";
    if (players == 2) play.Players(game.Heroes.Select(hero => hero.Name).ToArray());
    else play.Controls = true; // the keyboard as well as the two actions below

    play.TextFor = who => game.Describe(game.Find(who));
    play.StatusFor = who => !game.Ended ? GameStatus.Playing : game.HasWon(game.Find(who)) ? GameStatus.Won : GameStatus.Lost;
    play.State = () => new Dictionary<string, object>
    {
        ["caught"] = game.Heroes.ToDictionary(hero => hero.Name, hero => hero.Caught), ["seconds_left"] = game.SecondsLeft,
        ["places"] = game.Heroes.ToDictionary(hero => hero.Name, hero => new[] { hero.Place.X, hero.Place.Y }),
    };
    play.OnReset(seed => game.Restart(seed ?? 1));

    play.Action("walk", "Walk for some seconds.", said =>
    {
        FirefliesGame.Hero hero = game.Find(said.Player);
        var key = said.Text("direction") switch { "up" => hero.Up, "down" => hero.Down, "left" => hero.Left, _ => hero.Right };
        play.Press(said.Number("seconds"), key.ToString().ToLowerInvariant());
    }, Arg.Choice("direction", "Where to", "up", "down", "left", "right"),
        Arg.Number("seconds", "How long. In one second you walk about 160 pixels", 0.1, 4)).Lasts(0);
    play.Action("shine", "Open the lantern for one second.", said =>
    {
        FirefliesGame.Hero hero = game.Find(said.Player);
        if (hero.Oil <= 0) throw Playtest.CannotDo("The lantern is empty.");
        play.Press(1, hero.Shine.ToString().ToLowerInvariant());
    }).Lasts(0);
});
