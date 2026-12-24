// See ../README.md. Vectors, pictures, the camera and the older input.
using System;

namespace UnityEngine
{
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static Vector2 zero { get { return new Vector2(); } }
        public static Vector2 positiveInfinity { get { return new Vector2(float.PositiveInfinity, float.PositiveInfinity); } }
        public float magnitude { get { return (float)Math.Sqrt(x * x + y * y); } }
        public Vector2 normalized { get { float m = magnitude; return m < 1e-5f ? zero : new Vector2(x / m, y / m); } }
        public void Scale(Vector2 by) { x *= by.x; y *= by.y; }
        public static Vector2 ClampMagnitude(Vector2 v, float most) { return v.magnitude > most ? v.normalized * most : v; }
        public static Vector2 operator +(Vector2 a, Vector2 b) { return new Vector2(a.x + b.x, a.y + b.y); }
        public static Vector2 operator -(Vector2 a, Vector2 b) { return new Vector2(a.x - b.x, a.y - b.y); }
        public static Vector2 operator *(Vector2 a, float by) { return new Vector2(a.x * by, a.y * by); }
        public static implicit operator Vector2(Vector3 v) { return new Vector2(v.x, v.y); }
        public static implicit operator Vector3(Vector2 v) { return new Vector3(v.x, v.y, 0); }
    }

    public struct Vector3 { public float x, y, z; public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; } }

    public struct Color
    {
        public float r, g, b, a;
        public Color(float r, float g, float b, float a = 1) { this.r = r; this.g = g; this.b = b; this.a = a; }
    }

    public struct Rect
    {
        public float x, y, width, height;
        public Rect(float x, float y, float width, float height) { this.x = x; this.y = y; this.width = width; this.height = height; }
        public Vector2 center { get { return new Vector2(x + width / 2, y + height / 2); } }
    }

    public static class Mathf
    {
        public static float Abs(float a) { return Math.Abs(a); }
        public static float Min(float a, float b) { return Math.Min(a, b); }
        public static float Max(float a, float b) { return Math.Max(a, b); }
        public static int Max(int a, int b) { return Math.Max(a, b); }
        public static float Clamp(float a, float least, float most) { return Math.Max(least, Math.Min(most, a)); }
    }

    public enum TextureFormat { RGBA32 = 4 }

    public class Texture2D : Object
    {
        /// <summary>Only the stand-in has this: what is on the screen, from the bottom row up as in Unity.</summary>
        public static Func<int, int, byte[]> TheScreen;
        byte[] data = new byte[0];
        public int width { get; }
        public int height { get; }
        public Texture2D(int width, int height, TextureFormat format, bool mipChain) { this.width = width; this.height = height; }
        public static Texture2D whiteTexture { get { return new Texture2D(4, 4, TextureFormat.RGBA32, false); } }
        public void ReadPixels(Rect source, int destX, int destY, bool recalculateMipMaps) { data = TheScreen(width, height); }
        public byte[] GetRawTextureData() { return data; }
    }

    public sealed class Sprite : Object { public static Sprite Create(Texture2D texture, Rect rect, Vector2 pivot, float pixelsPerUnit) { return new Sprite(); } }
    public sealed class SpriteRenderer : Component { public Sprite sprite { get; set; } public Color color { get; set; } }
    public enum CameraClearFlags { SolidColor = 2 }
    public struct Ray { public Vector3 origin; }

    public sealed class Camera : Behaviour
    {
        public static Camera main { get { foreach (Object one in All) if (one is Camera camera && camera.gameObject.tag == "MainCamera") return camera; return null; } }
        public bool orthographic { get; set; }
        public float orthographicSize { get; set; }
        public CameraClearFlags clearFlags { get; set; }
        public Color backgroundColor { get; set; }
        public float farClipPlane { get; set; } = 1000;
        public int eventMask { get; set; } = -1;
        public Ray ScreenPointToRay(Vector3 position) { return new Ray { origin = position }; }
    }

    public class Collider : Component { public Rect Area; }
    public class Rigidbody : Component { }
    public class Collider2D : Component { }
    public class Rigidbody2D : Component { }
    public struct RaycastHit { public Collider collider { get; internal set; } public Rigidbody rigidbody { get { return null; } } }
    public struct RaycastHit2D { public Collider2D collider { get { return null; } } public Rigidbody2D rigidbody { get { return null; } } }

    public static class Physics
    {
        public static bool Raycast(Ray ray, out RaycastHit hit, float maxDistance, int layerMask)
        {
            hit = default;
            foreach (Object one in Object.All)
                if (one is Collider c && ray.origin.x >= c.Area.x && ray.origin.x < c.Area.x + c.Area.width && ray.origin.y >= c.Area.y
                    && ray.origin.y < c.Area.y + c.Area.height) hit = new RaycastHit { collider = c };
            return hit.collider != null;
        }
    }

    public static class Physics2D { public static RaycastHit2D GetRayIntersection(Ray ray, float distance, int layerMask) { return default; } }

    public sealed class GUIStyle { public int fontSize { get; set; } }
    public sealed class GUISkin { public GUIStyle label { get; } = new GUIStyle(); }
    public static class GUI { public static GUISkin skin { get; } = new GUISkin(); }
    public static class GUILayout { public static void Label(string text) { } }
    public enum EventType { KeyDown = 4 }
    public sealed class Event { public EventType type { get; set; } public char character { get; set; } }

    public struct Touch { }
    public class Gyroscope { }
    public class Compass { }
    public class LocationService { }
    public enum DeviceOrientation { Unknown }
    public enum IMECompositionMode { Auto, On, Off }

    /// <summary>The real keyboard, which nobody touches.</summary>
    public class Input
    {
        public static bool GetKey(KeyCode key) { return false; }
        public static bool GetKey(string name) { return false; }
        public static bool GetKeyDown(KeyCode key) { return false; }
        public static bool GetKeyDown(string name) { return false; }
        public static bool GetKeyUp(KeyCode key) { return false; }
        public static bool GetKeyUp(string name) { return false; }
        public static float GetAxis(string axisName) { return 0; }
        public static float GetAxisRaw(string axisName) { return 0; }
        public static bool GetButton(string buttonName) { return false; }
        public static bool GetButtonDown(string buttonName) { return false; }
        public static bool GetButtonUp(string buttonName) { return false; }
        public static bool GetMouseButton(int button) { return false; }
        public static bool GetMouseButtonDown(int button) { return false; }
        public static bool GetMouseButtonUp(int button) { return false; }
        public static string[] GetJoystickNames() { return new string[0]; }
        public static Vector3 mousePosition { get { return new Vector3(-1, -1, 0); } }
        public static Vector2 mouseScrollDelta { get { return new Vector2(); } }
        public static bool mousePresent { get { return false; } }
        public static bool anyKey { get { return false; } }
        public static bool anyKeyDown { get { return false; } }
        public static string inputString { get { return ""; } }
        public static int touchCount { get { return 0; } }
        public static Touch[] touches { get { return new Touch[0]; } }
        public static Touch GetTouch(int index) { return default; }
        public static bool touchSupported { get { return false; } }
        public static Vector3 acceleration { get { return default; } }
        public static Gyroscope gyro { get { return null; } }
        public static Compass compass { get { return null; } }
        public static LocationService location { get { return null; } }
        public static DeviceOrientation deviceOrientation { get { return default; } }
        public static string compositionString { get { return ""; } }
        public static void ResetInputAxes() { }
        public static bool multiTouchEnabled { get; set; }
        public static bool simulateMouseWithTouches { get; set; }
        public static IMECompositionMode imeCompositionMode { get; set; }
    }

    public enum KeyCode
    {
        None = 0, Backspace = 8, Tab = 9, Return = 13, Escape = 27, Space = 32, Quote = 39, Asterisk = 42, Plus = 43, Comma = 44,
        Minus = 45, Period = 46, Slash = 47, Alpha0 = 48, Alpha1, Alpha9 = 57, Semicolon = 59, Equals = 61, LeftBracket = 91,
        Backslash = 92, RightBracket = 93, BackQuote = 96, A = 97, B, D = 100, E, W = 119, Z = 122, Delete = 127, UpArrow = 273, DownArrow = 274,
        RightArrow = 275, LeftArrow = 276, Insert = 277, Home = 278, End = 279, PageUp = 280, PageDown = 281, F1 = 282, F12 = 293,
        RightShift = 303, LeftShift = 304, RightControl = 305, LeftControl = 306, RightAlt = 307, LeftAlt = 308, Mouse0 = 323, Mouse6 = 329,
        JoystickButton0 = 330, JoystickButton19 = 349,
    }
}
