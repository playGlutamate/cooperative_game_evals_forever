using System.Collections.Generic;
using Playtester;
using UnityEngine;

/// <summary>Everything about the playtest is here. The scene and the game do not know it.</summary>
static class FirefliesPlaytest
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Begin()
    {
        var holder = GameObject.Find("Fireflies");
        var game = holder == null ? null : holder.GetComponent<FirefliesGame>();
        if (game != null) UnityPlaytest.Describe(play => Describe(play, game));
    }

    static void Describe(Playtest play, FirefliesGame game)
    {
        play.Game = "Fireflies";
        play.About = "It is night. Walk with the arrow keys and catch every firefly before the sun rises. Hold space to shine: near "
                     + "fireflies come to you, but the oil runs down.";
        play.Controls = true; // the keyboard as well as the two actions below
        play.Text = () => game.Describe() + " " + game.Nearest();
        play.Status = () => game.Won ? GameStatus.Won : game.Lost ? GameStatus.Lost : GameStatus.Playing;
        play.State = () => new Dictionary<string, object> { { "x", game.Place.x }, { "y", game.Place.y }, { "caught", game.Caught } };
        play.OnReset(seed => game.Restart(seed ?? 1));

        play.Action("walk", "Walk for some seconds.", said => play.Press(said.Number("seconds"), said.Text("direction")),
            Arg.Choice("direction", "Where to", "up", "down", "left", "right"),
            Arg.Number("seconds", "How long. In one second you walk 3 steps", 0.1, 4)).Lasts(0);
        play.Action("shine", "Open the lantern for one second.", () =>
        {
            if (game.Oil <= 0) throw Playtest.CannotDo("The lantern is empty.");
            play.Press(1, "space");
        }).Lasts(0);
    }
}
