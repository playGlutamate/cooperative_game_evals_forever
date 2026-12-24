// Everything that this game hears goes into its text. Its picture is larger than the protocol allows, so clicks are scaled.
using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Input;
using Playtester;

using var game = new Probe();
MonoGamePlaytest.Run(game, play => play.Text = () => Json.Write(game.Heard));

sealed class Probe : Game
{
    public readonly Dictionary<string, object> Heard = new();
    readonly HashSet<string> keys = new(), pad = new();
    readonly List<string> down = new(), up = new();
    string typed = "";
    int updates, draws;
    double seconds;
    bool inactive;

    public Probe()
    {
        _ = new GraphicsDeviceManager(this) { PreferredBackBufferWidth = 1600, PreferredBackBufferHeight = 900 };
        IsFixedTimeStep = false; // the adapter must make time even
        Window.TextInput += (_, what) => typed += what.Character;
        Window.KeyDown += (_, what) => down.Add(what.Key.ToString());
        Window.KeyUp += (_, what) => up.Add(what.Key.ToString());
    }

    protected override void Update(GameTime time)
    {
        updates++;
        seconds += time.ElapsedGameTime.TotalSeconds;
        inactive |= !IsActive && updates > 10;
        foreach (Keys key in Keyboard.GetState().GetPressedKeys()) keys.Add(key.ToString());
        MouseState mouse = Mouse.GetState();
        if (mouse.LeftButton == ButtonState.Pressed) Heard["left"] = new[] { mouse.X, mouse.Y };
        if (mouse.RightButton == ButtonState.Pressed) Heard["right"] = new[] { mouse.X, mouse.Y };
        if (mouse.MiddleButton == ButtonState.Pressed) Mouse.SetPosition(800, 450);
        GamePadState one = GamePad.GetState(PlayerIndex.One);
        if (one.IsConnected && !Heard.ContainsKey("pad_since")) Heard["pad_since"] = updates;
        foreach (Buttons button in Enum.GetValues<Buttons>())
            if (one.IsButtonDown(button)) pad.Add(button.ToString());
        if (one.ThumbSticks.Left != Vector2.Zero) Heard["stick"] = new[] { one.ThumbSticks.Left.X, one.ThumbSticks.Left.Y };
        Heard["mouse"] = new[] { mouse.X, mouse.Y };
        Heard["wheel"] = new[] { mouse.ScrollWheelValue, mouse.HorizontalScrollWheelValue };
        Heard["keys"] = keys.OrderBy(k => k).ToArray();
        Heard["pad"] = pad.OrderBy(k => k).ToArray();
        Heard["down"] = down;
        Heard["up"] = up;
        Heard["typed"] = typed;
        Heard["updates"] = updates;
        Heard["seconds"] = Math.Round(seconds, 4);
        Heard["inactive"] = inactive;
        base.Update(time);
    }

    protected override void Draw(GameTime time)
    {
        draws++;
        Heard["draws"] = draws;
        // The colour says how many updates there were, so that a test can tell which frame a picture shows.
        GraphicsDevice.Clear(new Color(updates % 256, 20, 200));
        base.Draw(time);
    }
}
