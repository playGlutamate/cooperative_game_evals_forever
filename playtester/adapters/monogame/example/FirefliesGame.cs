using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Audio;
using Microsoft.Xna.Framework.Graphics;
using Microsoft.Xna.Framework.Input;

namespace Fireflies;

/// <summary>
/// A small game for one, for two who help each other, or for two who race. It knows nothing about playtester: everything about
/// the playtest is in Program.cs.
/// </summary>
public sealed class FirefliesGame : Game
{
    const int Width = 960, Height = 540, Count = 6, Night = 45;
    static readonly Color Grass = new(24, 44, 38), Mud = new(58, 44, 34), Glow = new(255, 232, 120);

    static readonly Hero[] Everybody =
    {
        new("red", new Color(200, 90, 70), Keys.Up, Keys.Down, Keys.Left, Keys.Right, Keys.Space),
        new("blue", new Color(80, 130, 220), Keys.W, Keys.S, Keys.A, Keys.D, Keys.Q),
    };

    readonly List<Vector2> flies = new();
    readonly List<Rectangle> mud = new();
    Random random = new(1);
    SpriteBatch? batch;
    Texture2D? pixel, light;
    SoundEffect? chime;
    KeyboardState before;

    /// <summary>One lantern. Each has its own keys, so that two can play on one keyboard.</summary>
    public sealed class Hero
    {
        public readonly string Name;
        public readonly Color Color;
        public readonly Keys Up, Down, Left, Right, Shine;
        public Vector2 Place;
        public int Caught;
        public double Oil;
        public bool Shining;

        public Hero(string name, Color color, Keys up, Keys down, Keys left, Keys right, Keys shine)
        {
            (Name, Color, Up, Down, Left, Right, Shine) = (name, color, up, down, left, right, shine);
        }
    }

    public readonly Hero[] Heroes;
    readonly bool race;

    public int Caught => Heroes.Sum(hero => hero.Caught);
    public double SecondsLeft { get; private set; }
    public bool Ended => Caught == Count || SecondsLeft <= 0;

    /// <summary>In a race, whoever caught more. Otherwise all win together, if they caught every firefly.</summary>
    public bool HasWon(Hero hero) =>
        Ended && (race ? Heroes.All(other => other == hero || other.Caught < hero.Caught) : Caught == Count);

    public Hero Find(string? name) => Heroes.FirstOrDefault(hero => hero.Name == name) ?? Heroes[0];

    public FirefliesGame(int players = 1, bool race = false)
    {
        Heroes = Everybody.Take(players).ToArray();
        this.race = race;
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
        var middle = new Vector2(Width / 2, Height / 2);
        SecondsLeft = Night;
        for (int i = 0; i < Heroes.Length; i++)
            (Heroes[i].Place, Heroes[i].Caught, Heroes[i].Oil, Heroes[i].Shining) = (middle + new Vector2(i * 40, 0), 0, 4, false);
        flies.Clear();
        mud.Clear();
        for (int i = 0; i < 3; i++) mud.Add(new Rectangle(random.Next(40, Width - 240), random.Next(80, Height - 160), 200, 110));
        while (flies.Count < Count)
        {
            var place = new Vector2(random.Next(40, Width - 40), random.Next(80, Height - 40));
            if (Vector2.Distance(place, middle) > 120) flies.Add(place);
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
        if (!Ended)
        {
            float seconds = (float)gameTime.ElapsedGameTime.TotalSeconds;
            SecondsLeft = Math.Max(0, SecondsLeft - seconds);
            foreach (Hero hero in Heroes) Move(hero, keys, seconds);
        }
        base.Update(gameTime);
    }

    void Move(Hero hero, KeyboardState keys, float seconds)
    {
        var way = Vector2.Zero;
        if (keys.IsKeyDown(hero.Left)) way.X--;
        if (keys.IsKeyDown(hero.Right)) way.X++;
        if (keys.IsKeyDown(hero.Up)) way.Y--;
        if (keys.IsKeyDown(hero.Down)) way.Y++;
        if (way != Vector2.Zero) way.Normalize();
        float speed = InMud(hero) ? 60 : 160;
        hero.Place = Vector2.Clamp(hero.Place + way * speed * seconds, new Vector2(16, 56), new Vector2(Width - 16, Height - 16));

        hero.Shining = keys.IsKeyDown(hero.Shine) && hero.Oil > 0;
        if (hero.Shining) hero.Oil = Math.Max(0, hero.Oil - seconds);
        for (int i = flies.Count - 1; i >= 0; i--)
        {
            Vector2 toHero = hero.Place - flies[i];
            if (hero.Shining && toHero.Length() < 200) flies[i] += Vector2.Normalize(toHero) * 110 * seconds;
            if (Vector2.Distance(hero.Place, flies[i]) > 22) continue;
            flies.RemoveAt(i);
            hero.Caught++;
            chime?.Play();
        }
    }

    bool InMud(Hero hero) => mud.Any(m => m.Contains(hero.Place));

    /// <summary>What this player sees, in words.</summary>
    public string Describe(Hero hero)
    {
        string score = string.Join(", ", Heroes.Select(one => $"{one.Name} has {one.Caught}"));
        if (Ended) return $"The night is over with {SecondsLeft:0} seconds left. Of {Count} fireflies, {score}.";
        string where = string.Join(", ", flies.OrderBy(f => Vector2.Distance(f, hero.Place)).Select(f => Where(f - hero.Place)));
        string ground = InMud(hero) ? " You stand in mud." : "";
        string others = string.Concat(Heroes.Where(one => one != hero).Select(one => $" {one.Name} is {Where(one.Place - hero.Place)}."));
        string caught = Heroes.Length == 1 ? $"{Caught} of {Count} caught." : $"Of {Count} fireflies, {score}.";
        return $"{caught} {SecondsLeft:0} seconds until sunrise. Oil for {hero.Oil:0.0} seconds.{ground}{others} Fireflies: {where}.";
    }

    static string Where(Vector2 to) =>
        $"{Math.Abs(to.X):0} {(to.X < 0 ? "left" : "right")} and {Math.Abs(to.Y):0} {(to.Y < 0 ? "up" : "down")}";

    protected override void Draw(GameTime gameTime)
    {
        GraphicsDevice.Clear(Grass);
        batch!.Begin(blendState: BlendState.AlphaBlend);
        foreach (Rectangle one in mud) batch.Draw(pixel, one, Mud);
        foreach (Hero hero in Heroes) Light(hero.Place, hero.Shining ? 400 : 150, Glow * 0.5f);
        foreach (Vector2 fly in flies)
        {
            Light(fly, 60, Glow * 0.8f);
            Box(fly, 6, Color.White);
        }
        foreach (Hero hero in Heroes)
        {
            Box(hero.Place, 24, hero.Color);
            Box(hero.Place - new Vector2(0, 16), 14, new Color(235, 200, 170));
        }
        // The night, the oil and the fireflies that were caught, along the top.
        batch.Draw(pixel, new Rectangle(0, 0, Width, 40), new Color(10, 16, 24));
        batch.Draw(pixel, new Rectangle(16, 14, (int)(400 * SecondsLeft / Night), 12), new Color(120, 150, 230));
        for (int i = 0; i < Heroes.Length; i++)
            batch.Draw(pixel, new Rectangle(440, 8 + i * 14, (int)(160 * Heroes[i].Oil / 4), 10), Heroes[i].Color);
        Color[] caught = Heroes.SelectMany(hero => Enumerable.Repeat(Heroes.Length == 1 ? Glow : hero.Color, hero.Caught)).ToArray();
        for (int i = 0; i < Count; i++)
            Box(new Vector2(Width - 24 - i * 24, 20), 14, i < caught.Length ? caught[i] : new Color(50, 60, 70));
        if (Ended) batch.Draw(pixel, new Rectangle(0, 40, Width, 500), (Caught == Count ? Glow : new Color(230, 120, 80)) * 0.5f);
        batch.End();
        base.Draw(gameTime);
    }

    void Box(Vector2 middle, int size, Color color) =>
        batch!.Draw(pixel, new Rectangle((int)middle.X - size / 2, (int)middle.Y - size / 2, size, size), color);

    void Light(Vector2 middle, float size, Color color) =>
        batch!.Draw(light, new Rectangle((int)(middle.X - size / 2), (int)(middle.Y - size / 2), (int)size, (int)size), color);
}
