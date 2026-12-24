using System.Collections.Generic;
using UnityEngine;
#if !ENABLE_LEGACY_INPUT_MANAGER
using UnityEngine.InputSystem;
#endif

/// <summary>
/// A small game that knows nothing about playtester. It makes everything that it needs by itself, so the scene holds only this
/// script. What an agent is told is in FirefliesPlaytest.cs.
/// </summary>
public sealed class FirefliesGame : MonoBehaviour
{
    public const int Count = 6;
    const float Night = 45, Width = 9, Height = 4.4f;

    sealed class Fly
    {
        public Vector2 Place;
        public Transform Body;
    }

    readonly List<Fly> flies = new List<Fly>();
    Transform hero;
    Sprite dot;

    public Vector2 Place { get; private set; }
    public int Caught { get; private set; }
    public float SecondsLeft { get; private set; }
    public float Oil { get; private set; }
    public bool Shining { get; private set; }
    public bool Won { get { return Caught == Count; } }
    public bool Lost { get { return !Won && SecondsLeft <= 0; } }

    void Awake()
    {
        var eye = new GameObject("Camera") { tag = "MainCamera" }.AddComponent<Camera>();
        eye.orthographic = true;
        eye.orthographicSize = 5;
        eye.transform.position = new Vector3(0, 0, -10);
        eye.clearFlags = CameraClearFlags.SolidColor;
        eye.backgroundColor = new Color(0.1f, 0.17f, 0.15f);
        eye.gameObject.AddComponent<AudioListener>();
        dot = Sprite.Create(Texture2D.whiteTexture, new Rect(0, 0, 4, 4), new Vector2(0.5f, 0.5f), 4);
        hero = Make("Hero", 0.45f, new Color(0.8f, 0.4f, 0.3f));
        Restart(1);
    }

    Transform Make(string title, float size, Color color)
    {
        var body = new GameObject(title);
        var picture = body.AddComponent<SpriteRenderer>();
        picture.sprite = dot;
        picture.color = color;
        body.transform.localScale = new Vector3(size, size, 1);
        return body.transform;
    }

    public void Restart(int seed)
    {
        foreach (Fly fly in flies) Destroy(fly.Body.gameObject);
        flies.Clear();
        var random = new System.Random(seed);
        Place = Vector2.zero;
        Caught = 0;
        SecondsLeft = Night;
        Oil = 4;
        while (flies.Count < Count)
        {
            var place = new Vector2((float)random.NextDouble() * 2 - 1, (float)random.NextDouble() * 2 - 1);
            place.Scale(new Vector2(Width - 1, Height - 1));
            if (place.magnitude > 2) flies.Add(new Fly { Place = place, Body = Make("Firefly", 0.2f, new Color(1, 0.9f, 0.5f)) });
        }
        Show();
    }

    static Vector2 Way()
    {
#if ENABLE_LEGACY_INPUT_MANAGER
        return new Vector2(Input.GetAxisRaw("Horizontal"), Input.GetAxisRaw("Vertical"));
#else
        Keyboard keys = Keyboard.current;
        if (keys == null) return Vector2.zero;
        return new Vector2((keys.rightArrowKey.isPressed ? 1 : 0) - (keys.leftArrowKey.isPressed ? 1 : 0),
            (keys.upArrowKey.isPressed ? 1 : 0) - (keys.downArrowKey.isPressed ? 1 : 0));
#endif
    }

    static bool Shines()
    {
#if ENABLE_LEGACY_INPUT_MANAGER
        return Input.GetKey(KeyCode.Space);
#else
        return Keyboard.current != null && Keyboard.current.spaceKey.isPressed;
#endif
    }

    void Update()
    {
        if (Won || Lost) return;
        SecondsLeft = Mathf.Max(0, SecondsLeft - Time.deltaTime);
        Vector2 place = Place + Vector2.ClampMagnitude(Way(), 1) * (3 * Time.deltaTime);
        Place = new Vector2(Mathf.Clamp(place.x, -Width, Width), Mathf.Clamp(place.y, -Height, Height));
        Shining = Oil > 0 && Shines();
        if (Shining) Oil = Mathf.Max(0, Oil - Time.deltaTime);
        for (int i = flies.Count - 1; i >= 0; i--)
        {
            Vector2 way = Place - flies[i].Place;
            if (Shining && way.magnitude < 4) flies[i].Place += way.normalized * (2 * Time.deltaTime);
            if (way.magnitude > 0.4f) continue;
            Destroy(flies[i].Body.gameObject);
            flies.RemoveAt(i);
            Caught++;
        }
        Show();
    }

    void Show()
    {
        hero.position = Place;
        foreach (Fly fly in flies) fly.Body.position = fly.Place;
    }

    void OnGUI()
    {
        GUI.skin.label.fontSize = Screen.height / 28;
        GUILayout.Label(Describe());
    }

    /// <summary>What a player sees, in words.</summary>
    public string Describe()
    {
        if (Won) return "You caught all " + Count + " fireflies, with " + SecondsLeft.ToString("0") + " seconds to spare.";
        if (Lost) return "The sun rises. You caught " + Caught + " of " + Count + " fireflies.";
        return Caught + " of " + Count + " caught. " + SecondsLeft.ToString("0") + " seconds until sunrise. Oil for "
               + Oil.ToString("0.0") + " seconds.";
    }

    /// <summary>The way to the nearest firefly, for somebody who cannot see the picture.</summary>
    public string Nearest()
    {
        Vector2 best = Vector2.positiveInfinity;
        foreach (Fly fly in flies)
            if ((fly.Place - Place).magnitude < best.magnitude) best = fly.Place - Place;
        if (flies.Count == 0) return "";
        return "The nearest firefly is " + Mathf.Abs(best.x).ToString("0.0") + (best.x < 0 ? " left and " : " right and ")
               + Mathf.Abs(best.y).ToString("0.0") + (best.y < 0 ? " down." : " up.");
    }
}
