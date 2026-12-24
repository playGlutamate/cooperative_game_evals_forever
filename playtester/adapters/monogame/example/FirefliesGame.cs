using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Audio;
using Microsoft.Xna.Framework.Graphics;
using Microsoft.Xna.Framework.Input;

namespace Fireflies;

/// <summary>A small game that knows nothing about playtester. Everything about the playtest is in Program.cs.</summary>
public sealed class FirefliesGame : Game
{
    const int Width = 960, Height = 540, Count = 6, Night = 45;
    static readonly Color Grass = new(24, 44, 38), Mud = new(58, 44, 34), Glow = new(255, 232, 120);

    readonly List<Vector2> flies = new();
    readonly List<Rectangle> mud = new();
    Random random = new(1);
    SpriteBatch? batch;
    Texture2D? pixel, light;
    SoundEffect? chime;
    KeyboardState before;

    public Vector2 Player { get; private set; }
    public int Caught { get; private set; }
    public double SecondsLeft { get; private set; }
    public double Oil { get; private set; }
    public bool Shining { get; private set; }
    public bool Won => Caught == Count;
    public bool Lost => !Won && SecondsLeft <= 0;

    public FirefliesGame()
    {
        _ = new GraphicsDeviceManager(this) { PreferredBackBufferWidth = Width, PreferredBackBufferHeight = Height };
        IsMouseVisible = true;
        Window.Title = "Fireflies";
    }

    protected override void Initialize()
    {
        Restart(1);
        base.Initialize();
    }

    public void Restart(int seed)
    {
        random = new Random(seed);
        Player = new Vector2(Width / 2, Height / 2);
        (Caught, SecondsLeft, Oil) = (0, Night, 4);
        flies.Clear();
        mud.Clear();
        for (int i = 0; i < 3; i++) mud.Add(new Rectangle(random.Next(40, Width - 240), random.Next(80, Height - 160), 200, 110));
        while (flies.Count < Count)
        {
            var place = new Vector2(random.Next(40, Width - 40), random.Next(80, Height - 40));
            if (Vector2.Distance(place, Player) > 120) flies.Add(place);
        }
    }

    protected override void LoadContent()
    {
        batch = new SpriteBatch(GraphicsDevice);
        pixel = new Texture2D(GraphicsDevice, 1, 1);
        pixel.SetData(new[] { Color.White });
        const int size = 128;
        light = new Texture2D(GraphicsDevice, size, size);
        light.SetData(Enumerable.Range(0, size * size).Select(i =>
        {
            float far = Vector2.Distance(new Vector2(i % size, i / size), new Vector2(size / 2f)) / (size / 2f);
            return Color.White * MathF.Max(0, 1 - far) * MathF.Max(0, 1 - far);
        }).ToArray());
        const int rate = 22050;
        chime = new SoundEffect(Enumerable.Range(0, rate / 4).SelectMany(i =>
            BitConverter.GetBytes((short)(Math.Sin(i * 880 * Math.Tau / rate) * 6000 * (1 - i * 4.0 / rate)))).ToArray(), rate, AudioChannels.Mono);
    }

    protected override void Update(GameTime gameTime)
    {
        KeyboardState keys = Keyboard.GetState();
        if (keys.IsKeyDown(Keys.Escape)) Exit();
        if (keys.IsKeyDown(Keys.R) && before.IsKeyUp(Keys.R)) Restart(random.Next());
        before = keys;
        if (!Won && !Lost) Play(keys, (float)gameTime.ElapsedGameTime.TotalSeconds);
        base.Update(gameTime);
    }

    void Play(KeyboardState keys, float seconds)
    {
        SecondsLeft = Math.Max(0, SecondsLeft - seconds);
        var way = Vector2.Zero;
        if (keys.IsKeyDown(Keys.Left)) way.X--;
        if (keys.IsKeyDown(Keys.Right)) way.X++;
        if (keys.IsKeyDown(Keys.Up)) way.Y--;
        if (keys.IsKeyDown(Keys.Down)) way.Y++;
        if (way != Vector2.Zero) way.Normalize();
        float speed = mud.Any(m => m.Contains(Player)) ? 60 : 160;
        Player = Vector2.Clamp(Player + way * speed * seconds, new Vector2(16, 56), new Vector2(Width - 16, Height - 16));

        Shining = keys.IsKeyDown(Keys.Space) && Oil > 0;
        if (Shining) Oil = Math.Max(0, Oil - seconds);
        for (int i = flies.Count - 1; i >= 0; i--)
        {
            Vector2 toPlayer = Player - flies[i];
            if (Shining && toPlayer.Length() < 200) flies[i] += Vector2.Normalize(toPlayer) * 110 * seconds;
            if (Vector2.Distance(Player, flies[i]) > 22) continue;
            flies.RemoveAt(i);
            Caught++;
            chime?.Play();
        }
    }

    /// <summary>What a player sees, in words.</summary>
    public string Describe()
    {
        if (Won) return $"You caught all {Count} fireflies, with {SecondsLeft:0} seconds to spare.";
        if (Lost) return $"The sun rises. You caught {Caught} of {Count} fireflies.";
        string where = string.Join(", ", flies.OrderBy(f => Vector2.Distance(f, Player)).Select(Where));
        string ground = mud.Any(m => m.Contains(Player)) ? " You stand in mud." : "";
        return $"{Caught} of {Count} caught. {SecondsLeft:0} seconds until sunrise. Oil for {Oil:0.0} seconds.{ground} Fireflies: {where}.";
    }

    string Where(Vector2 fly)
    {
        Vector2 to = fly - Player;
        return $"{Math.Abs(to.X):0} {(to.X < 0 ? "left" : "right")} and {Math.Abs(to.Y):0} {(to.Y < 0 ? "up" : "down")}";
    }

    protected override void Draw(GameTime gameTime)
    {
        GraphicsDevice.Clear(Grass);
        batch!.Begin(blendState: BlendState.AlphaBlend);
        foreach (Rectangle one in mud) batch.Draw(pixel, one, Mud);
        float reach = Shining ? 400 : 150;
        Light(Player, reach, Glow * 0.5f);
        foreach (Vector2 fly in flies)
        {
            Light(fly, 60, Glow * 0.8f);
            Box(fly, 6, Color.White);
        }
        Box(Player, 24, new Color(190, 90, 70));
        Box(Player - new Vector2(0, 16), 14, new Color(235, 200, 170));
        // The night, the oil and the fireflies, along the top.
        batch.Draw(pixel, new Rectangle(0, 0, Width, 40), new Color(10, 16, 24));
        batch.Draw(pixel, new Rectangle(16, 14, (int)(400 * SecondsLeft / Night), 12), new Color(120, 150, 230));
        batch.Draw(pixel, new Rectangle(440, 14, (int)(160 * Oil / 4), 12), new Color(230, 150, 60));
        for (int i = 0; i < Count; i++) Box(new Vector2(Width - 24 - i * 24, 20), 14, i < Caught ? Glow : new Color(50, 60, 70));
        if (Won) batch.Draw(pixel, new Rectangle(0, 40, Width, 500), Glow * 0.4f);
        if (Lost) batch.Draw(pixel, new Rectangle(0, 40, Width, 500), new Color(230, 120, 80) * 0.6f);
        batch.End();
        base.Draw(gameTime);
    }

    void Box(Vector2 middle, int size, Color color) =>
        batch!.Draw(pixel, new Rectangle((int)middle.X - size / 2, (int)middle.Y - size / 2, size, size), color);

    void Light(Vector2 middle, float size, Color color) =>
        batch!.Draw(light, new Rectangle((int)(middle.X - size / 2), (int)(middle.Y - size / 2), (int)size, (int)size), color);
}
