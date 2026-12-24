// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
//
// The trick: this class is in no namespace. C# looks there before it looks into `using UnityEngine;`, so `Input` in your scripts
// means this class, and no script has to change. While an agent plays, it answers with what the agent holds. Otherwise it passes
// each call on to Unity. A member of UnityEngine.Input that is missing here can be reached by its full name.
//
// Scripts in an assembly definition of their own need Playtester.Input in its references. `playtester init` adds it. To switch
// this off, add PLAYTESTER_KEEP_INPUT to the scripting define symbols.
#nullable disable
#if ENABLE_LEGACY_INPUT_MANAGER
using Playtester;
using UnityEngine;

public static class Input
{
    static VirtualInput Agent { get { return UnityPlaytest.Input; } }
    static InputNames Names { get { return UnityPlaytest.Names; } }

    public static bool GetKey(KeyCode key)
    {
        if (Agent == null) return UnityEngine.Input.GetKey(key);
        return IsButton(key, out string button, out bool mouse)
            ? mouse ? Agent.Mouse(button) : Agent.Pad(button)
            : Agent.Key(UnityKeys.Name(key));
    }

    public static bool GetKeyDown(KeyCode key)
    {
        if (Agent == null) return UnityEngine.Input.GetKeyDown(key);
        return IsButton(key, out string button, out bool mouse)
            ? mouse ? Agent.MousePressed(button) : Agent.PadPressed(button)
            : Agent.KeyPressed(UnityKeys.Name(key));
    }

    public static bool GetKeyUp(KeyCode key)
    {
        if (Agent == null) return UnityEngine.Input.GetKeyUp(key);
        return IsButton(key, out string button, out bool mouse)
            ? mouse ? Agent.MouseReleased(button) : Agent.PadReleased(button)
            : Agent.KeyReleased(UnityKeys.Name(key));
    }

    public static bool GetKey(string name) { return Agent == null ? UnityEngine.Input.GetKey(name) : Names.Held(name); }
    public static bool GetKeyDown(string name) { return Agent == null ? UnityEngine.Input.GetKeyDown(name) : Names.Pressed(name); }
    public static bool GetKeyUp(string name) { return Agent == null ? UnityEngine.Input.GetKeyUp(name) : Names.Released(name); }

    public static float GetAxis(string axisName)
    {
        return Agent == null ? UnityEngine.Input.GetAxis(axisName) : Names.GetAxis(axisName, false);
    }

    public static float GetAxisRaw(string axisName)
    {
        return Agent == null ? UnityEngine.Input.GetAxisRaw(axisName) : Names.GetAxis(axisName, true);
    }

    public static bool GetButton(string buttonName)
    {
        return Agent == null ? UnityEngine.Input.GetButton(buttonName) : Names.Button(buttonName);
    }

    public static bool GetButtonDown(string buttonName)
    {
        return Agent == null ? UnityEngine.Input.GetButtonDown(buttonName) : Names.ButtonPressed(buttonName);
    }

    public static bool GetButtonUp(string buttonName)
    {
        return Agent == null ? UnityEngine.Input.GetButtonUp(buttonName) : Names.ButtonReleased(buttonName);
    }

    public static bool GetMouseButton(int button)
    {
        return Agent == null ? UnityEngine.Input.GetMouseButton(button) : Agent.Mouse(MouseButton(button));
    }

    public static bool GetMouseButtonDown(int button)
    {
        return Agent == null ? UnityEngine.Input.GetMouseButtonDown(button) : Agent.MousePressed(MouseButton(button));
    }

    public static bool GetMouseButtonUp(int button)
    {
        return Agent == null ? UnityEngine.Input.GetMouseButtonUp(button) : Agent.MouseReleased(MouseButton(button));
    }

    public static Vector3 mousePosition
    {
        get { return Agent == null ? UnityEngine.Input.mousePosition : new Vector3(Agent.MouseX, Screen.height - Agent.MouseY, 0); }
    }

    public static Vector2 mouseScrollDelta
    {
        get { return Agent == null ? UnityEngine.Input.mouseScrollDelta : new Vector2(Agent.ScrolledRight, -Agent.ScrolledDown); }
    }

    public static bool mousePresent { get { return Agent != null || UnityEngine.Input.mousePresent; } }
    public static bool anyKey { get { return Agent == null ? UnityEngine.Input.anyKey : Agent.AnyHeld; } }
    public static bool anyKeyDown { get { return Agent == null ? UnityEngine.Input.anyKeyDown : Agent.AnyPressed; } }

    public static string inputString
    {
        get
        {
            if (Agent == null) return UnityEngine.Input.inputString;
            if (Agent.KeyPressed("backspace")) return "\b";
            return Agent.Typed.Length == 0 && Agent.KeyPressed("enter") ? "\n" : Agent.Typed;
        }
    }

    public static string[] GetJoystickNames()
    {
        if (Agent == null) return UnityEngine.Input.GetJoystickNames();
        return Agent.PadConnected ? new[] { "Playtester" } : new string[0];
    }

    // An agent has no touch screen and no sensors. These are Unity's own.
    public static Touch[] touches { get { return UnityEngine.Input.touches; } }
    public static int touchCount { get { return UnityEngine.Input.touchCount; } }
    public static Touch GetTouch(int index) { return UnityEngine.Input.GetTouch(index); }
    public static bool touchSupported { get { return UnityEngine.Input.touchSupported; } }
    public static Vector3 acceleration { get { return UnityEngine.Input.acceleration; } }
    public static Gyroscope gyro { get { return UnityEngine.Input.gyro; } }
    public static Compass compass { get { return UnityEngine.Input.compass; } }
    public static LocationService location { get { return UnityEngine.Input.location; } }
    public static DeviceOrientation deviceOrientation { get { return UnityEngine.Input.deviceOrientation; } }
    public static string compositionString { get { return UnityEngine.Input.compositionString; } }
    public static void ResetInputAxes() { UnityEngine.Input.ResetInputAxes(); }

    public static bool multiTouchEnabled
    {
        get { return UnityEngine.Input.multiTouchEnabled; }
        set { UnityEngine.Input.multiTouchEnabled = value; }
    }

    public static bool simulateMouseWithTouches
    {
        get { return UnityEngine.Input.simulateMouseWithTouches; }
        set { UnityEngine.Input.simulateMouseWithTouches = value; }
    }

    public static IMECompositionMode imeCompositionMode
    {
        get { return UnityEngine.Input.imeCompositionMode; }
        set { UnityEngine.Input.imeCompositionMode = value; }
    }

    static string MouseButton(int button)
    {
        return button >= 0 && button < VirtualInput.MouseButtons.Length ? VirtualInput.MouseButtons[button] : "";
    }

    static bool IsButton(KeyCode key, out string button, out bool mouse)
    {
        mouse = key >= KeyCode.Mouse0 && key <= KeyCode.Mouse6;
        bool pad = key >= KeyCode.JoystickButton0 && key <= KeyCode.JoystickButton19;
        button = mouse ? MouseButton(key - KeyCode.Mouse0) : pad ? InputNames.PadButton(key - KeyCode.JoystickButton0) : "";
        return mouse || pad;
    }
}
#endif
