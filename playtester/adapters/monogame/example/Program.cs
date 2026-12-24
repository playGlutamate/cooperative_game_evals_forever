using System.Collections.Generic;
using Playtester;

using var game = new Fireflies.FirefliesGame();

// Without an agent this is the same as game.Run().
MonoGamePlaytest.Run(game, play =>
{
    play.About = "It is night in the garden. Walk with the arrow keys and catch every firefly in your lantern before the sun rises. "
                 + "Mud is slow. Hold space to shine: near fireflies come to you, but the oil runs down.";
    play.Controls = true; // the keyboard as well as the two actions below
    play.Text = () => game.Describe();
    play.Status = () => game.Won ? GameStatus.Won : game.Lost ? GameStatus.Lost : GameStatus.Playing;
    play.State = () => new Dictionary<string, object>
    {
        ["x"] = game.Player.X, ["y"] = game.Player.Y, ["caught"] = game.Caught, ["seconds_left"] = game.SecondsLeft, ["oil"] = game.Oil,
    };
    play.OnReset(seed => game.Restart(seed ?? 1));

    var direction = Arg.Choice("direction", "Where to", "up", "down", "left", "right");
    play.Action("walk", "Walk for some seconds.", said => play.Press(said.Number("seconds"), said.Text("direction")),
        direction, Arg.Number("seconds", "How long. In one second you walk about 160 pixels", 0.1, 4)).Lasts(0);
    play.Action("shine", "Open the lantern for one second.", () =>
    {
        if (game.Oil <= 0) throw Playtest.CannotDo("The lantern is empty.");
        play.Press(1, "space");
    }).Lasts(0);
});
