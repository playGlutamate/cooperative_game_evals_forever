// A game's own scripts, in no namespace, as most are. They ask Unity's input and know nothing about playtester.
using System.Collections.Generic;
using Playtester;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif
#if WITH_UI
using UnityEngine.UI;
using UnityEngine.EventSystems;
#endif

public sealed class Probe : MonoBehaviour
{
    public static readonly Dictionary<string, object> Heard = new Dictionary<string, object>();
    static readonly SortedSet<string> keys = new SortedSet<string>();
    static string typed = "", messages = "";
    static int updates, jumps, clicks;
    static float seconds, axis;

    void Update()
    {
        updates++;
        seconds += Time.deltaTime;
#if ENABLE_LEGACY_INPUT_MANAGER
        foreach (KeyCode key in System.Enum.GetValues(typeof(KeyCode)))
            if (Input.GetKey(key)) keys.Add(key.ToString());
        if (Input.GetButtonDown("Jump")) jumps++;
        if (Input.GetKey("left ctrl")) keys.Add("by name: left ctrl");
        axis = Mathf.Max(axis, Input.GetAxis("Horizontal"));
        typed += Input.inputString;
        if (Input.GetMouseButtonDown(0)) Heard["left"] = new[] { Input.mousePosition.x, Input.mousePosition.y };
        if (Input.mouseScrollDelta.y != 0) Heard["scroll"] = Input.mouseScrollDelta.y;
        Heard["touches"] = Input.touchCount;
        if (Input.GetKeyDown(KeyCode.B)) throw new System.InvalidOperationException("a broken wheel");
        if (Input.GetKeyDown(KeyCode.E)) Application.Quit();
#endif
#if ENABLE_INPUT_SYSTEM
        foreach (Key key in System.Enum.GetValues(typeof(Key)))
            if (Keyboard.current != null && Keyboard.current[key].isPressed) keys.Add("new " + key);
        if (Mouse.current != null && Mouse.current.state.buttons != 0) Heard["new_mouse"] = new[] { Mouse.current.state.position.x, Mouse.current.state.position.y, Mouse.current.state.buttons };
        if (Gamepad.current != null && Gamepad.current.state.buttons != 0) Heard["new_pad"] = new[] { Gamepad.current.state.buttons, Gamepad.current.state.leftStick.y };
#endif
    }

    void OnMouseDown() { messages += "down "; }
    void OnMouseUpAsButton() { messages += "clicked "; }
    void OnMouseEnter() { messages += "enter "; }
    void OnMouseExit() { messages += "exit "; }

    public static void Scene()
    {
        new GameObject("Eye") { tag = "MainCamera" }.AddComponent<Camera>();
        var body = new GameObject("Probe");
        body.AddComponent<Probe>();
        body.AddComponent<Collider>().Area = new Rect(100, 100, 100, 100);
        var setup = new GameObject("Setup").AddComponent<PlaytestSetup>();
        setup.about = "Press what you like.";
#if WITH_UI
        new GameObject("Canvas").AddComponent<Canvas>();
        var system = new GameObject("EventSystem");
        system.AddComponent<EventSystem>();
        system.AddComponent<StandaloneInputModule>();
        var button = new GameObject("Start");
        button.transform.position = new Vector3(800, 450, 0);
        button.AddComponent<Text>().text = "Start game";
        button.AddComponent<Button>().onClick.AddListener(() => clicks++);
        var field = new GameObject("Name");
        field.transform.position = new Vector3(400, 200, 0);
        field.AddComponent<TMPro.TextMeshProUGUI>().text = "Your name";
        field.AddComponent<TMPro.TMP_InputField>();
        Heard["ui"] = true;
#endif
    }

    public static Dictionary<string, object> Tell()
    {
        Heard["keys"] = keys;
        Heard["typed"] = typed;
        Heard["messages"] = messages;
        Heard["updates"] = updates;
        Heard["seconds"] = System.Math.Round(seconds, 3);
        Heard["jumps"] = jumps;
        Heard["axis"] = System.Math.Round(axis, 3);
        Heard["clicks"] = clicks;
#if WITH_UI
        foreach (var field in Resources.FindObjectsOfTypeAll<TMPro.TMP_InputField>()) Heard["field"] = field.text;
#endif
        return Heard;
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    static void Begin()
    {
        UnityPlaytest.Describe(play =>
        {
            play.State = Tell;
            if (System.Environment.GetEnvironmentVariable("STAND_IN_RESET") != null) play.OnReset(UnityPlaytest.LoadFirstScene);
        });
    }
}
