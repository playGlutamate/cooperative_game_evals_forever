// See ../README.md. Objects, components, coroutines and the loop.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

namespace UnityEngine
{
    public class Object
    {
        internal bool destroyed;
        internal static readonly List<Object> All = new List<Object>();
        public string name { get; set; } = "";
        public Object() { All.Add(this); }
        public static void DontDestroyOnLoad(Object target) { ((GameObject)target).keep = true; }

        public static void Destroy(Object target)
        {
            if (target == null || target.destroyed) return;
            if (target is GameObject body)
                foreach (Component part in body.parts.ToArray()) Destroy(part);
            target.destroyed = true;
            All.Remove(target);
            if (target is MonoBehaviour script) script.Tell("OnDestroy");
        }

        public static bool operator ==(Object a, Object b)
        {
            bool noA = a is null || a.destroyed, noB = b is null || b.destroyed;
            return noA || noB ? noA && noB : ReferenceEquals(a, b);
        }

        public static bool operator !=(Object a, Object b) { return !(a == b); }
        public override bool Equals(object other) { return ReferenceEquals(this, other); }
        public override int GetHashCode() { return base.GetHashCode(); }
        public static implicit operator bool(Object one) { return one != null; }
    }

    public class Component : Object
    {
        public GameObject gameObject { get; internal set; }
        public Transform transform { get { return gameObject.transform; } }
        public T GetComponent<T>() { return gameObject.GetComponent<T>(); }
        public T GetComponentInParent<T>() { return gameObject.GetComponent<T>(); }
        public T[] GetComponentsInParent<T>() { return gameObject.parts.OfType<T>().ToArray(); }
        public bool TryGetComponent<T>(out T found) { found = GetComponent<T>(); return found != null; }
    }

    public class Behaviour : Component
    {
        public bool enabled { get; set; } = true;
        public bool isActiveAndEnabled { get { return enabled && !destroyed; } }
    }

    public class Coroutine { }
    public class YieldInstruction { }
    public sealed class WaitForEndOfFrame : YieldInstruction { }

    public class MonoBehaviour : Behaviour
    {
        internal bool started;
        internal readonly List<(IEnumerator Steps, bool AtEnd)> waiting = new List<(IEnumerator, bool)>();

        public Coroutine StartCoroutine(IEnumerator steps) { Advance(steps); return new Coroutine(); }

        internal void Advance(IEnumerator steps)
        {
            if (!destroyed && steps.MoveNext()) waiting.Add((steps, steps.Current is WaitForEndOfFrame));
        }

        internal void Run(bool atEnd)
        {
            var now = waiting.Where(one => one.AtEnd == atEnd).ToList();
            waiting.RemoveAll(one => one.AtEnd == atEnd);
            foreach (var one in now) Advance(one.Steps);
        }

        internal bool Tell(string message)
        {
            MethodInfo method = null;
            for (Type type = GetType(); type != null && method == null; type = type.BaseType)
                method = type.GetMethod(message, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly,
                    null, Type.EmptyTypes, null);
            if (method == null) return false;
            Player.Guard(() => method.Invoke(this, null));
            return true;
        }
    }

    public sealed class GameObject : Object
    {
        internal readonly List<Component> parts = new List<Component>();
        internal bool keep;
        public string tag { get; set; } = "Untagged";
        public Transform transform { get; }
        public GameObject gameObject { get { return this; } }
        public SceneManagement.Scene scene { get { return new SceneManagement.Scene("Main"); } }
        public GameObject() : this("New Game Object") { }
        public GameObject(string name) { this.name = name; transform = (Transform)Add(new Transform()); }

        Component Add(Component part)
        {
            part.gameObject = this;
            part.name = name;
            parts.Add(part);
            return part;
        }

        public T AddComponent<T>() where T : Component
        {
            var part = (T)Activator.CreateInstance(typeof(T), true);
            Add(part);
            if (part is MonoBehaviour script) script.Tell("Awake");
            return part;
        }

        public T GetComponent<T>() { return parts.OfType<T>().FirstOrDefault(); }
        public bool TryGetComponent<T>(out T found) { found = GetComponent<T>(); return found != null; }
        public static GameObject Find(string name) { return All.OfType<GameObject>().FirstOrDefault(one => one.name == name); }

        public void SendMessage(string message, SendMessageOptions options)
        {
            bool heard = parts.OfType<MonoBehaviour>().ToList().Aggregate(false, (any, one) => any | one.Tell(message));
            if (!heard && options == SendMessageOptions.RequireReceiver) throw new Exception("nobody hears " + message);
        }
    }

    public enum SendMessageOptions { RequireReceiver, DontRequireReceiver }

    public class Transform : Component
    {
        public Vector3 position { get; set; }
        public Vector3 localScale { get; set; }
        public Vector3 TransformPoint(Vector3 place) { return new Vector3(place.x + position.x, place.y + position.y, 0); }
    }

    public sealed class RectTransform : Transform { public Rect rect { get; set; } }

    public static class Resources
    {
        public static T[] FindObjectsOfTypeAll<T>() { return Object.All.OfType<T>().ToArray(); }
    }

    public static class Time
    {
        public static float captureDeltaTime { get; set; }
        public static float timeScale { get; set; } = 1;
        public static float deltaTime { get { return (captureDeltaTime > 0 ? captureDeltaTime : 0.007f) * timeScale; } }
        public static int frameCount { get; internal set; }
    }

    public static class Screen
    {
        public static int width = 1600, height = 900;
    }

    public static class Application
    {
        public delegate void LogCallback(string condition, string stackTrace, LogType type);
        public static event LogCallback logMessageReceivedThreaded;
        public static event Action quitting;
        public static bool isBatchMode { get; set; }
        public static bool runInBackground { get; set; }
        public static int targetFrameRate { get; set; }
        public static string unityVersion { get { return "6000.0.1f1"; } }
        public static string productName { get { return "Stand In"; } }
        public static string version { get { return "0.3"; } }
        public static RuntimePlatform platform { get { return RuntimePlatform.LinuxPlayer; } }
        public static void Quit() { if (!Player.quit) { Player.quit = true; quitting?.Invoke(); } }
        internal static void Hear(string message, string trace, LogType type) { logMessageReceivedThreaded?.Invoke(message, trace, type); }
    }

    public enum RuntimePlatform { OSXEditor = 0, WindowsEditor = 7, LinuxPlayer = 13, LinuxEditor = 16 }
    public enum LogType { Error, Assert, Warning, Log, Exception }

    public static class Debug
    {
        static void Say(object message, string trace, LogType type)
        {
            Console.Error.WriteLine(type + ": " + message + (trace == "" ? "" : "\n" + trace));
            Application.Hear(message.ToString(), trace, type);
        }

        public static bool developerConsoleVisible { get; set; }
        public static void Log(object message) { Say(message, "", LogType.Log); }
        public static void LogWarning(object message) { Say(message, "", LogType.Warning); }
        public static void LogError(object message) { Say(message, "", LogType.Error); }
        public static void LogException(Exception error) { Say(error.GetType().Name + ": " + error.Message, error.StackTrace, LogType.Exception); }
    }

    public static class QualitySettings { public static int vSyncCount { get; set; } }
    public sealed class AudioListener : Behaviour { public static float volume { get; set; } = 1; }
    public static class SystemInfo { public static Rendering.GraphicsDeviceType graphicsDeviceType { get; set; } = Rendering.GraphicsDeviceType.OpenGLCore; }

    public enum RuntimeInitializeLoadType { AfterSceneLoad, BeforeSceneLoad, AfterAssembliesLoaded, BeforeSplashScreen, SubsystemRegistration }

    [AttributeUsage(AttributeTargets.Method)]
    public sealed class RuntimeInitializeOnLoadMethodAttribute : Scripting.PreserveAttribute
    {
        public RuntimeInitializeLoadType loadType { get; }
        public RuntimeInitializeOnLoadMethodAttribute(RuntimeInitializeLoadType loadType) { this.loadType = loadType; }
    }

    [AttributeUsage(AttributeTargets.Class)] public sealed class DefaultExecutionOrder : Attribute { public int order { get; } public DefaultExecutionOrder(int order) { this.order = order; } }
    [AttributeUsage(AttributeTargets.Class)] public sealed class AddComponentMenu : Attribute { public AddComponentMenu(string menuName) { } }
    [AttributeUsage(AttributeTargets.Class)] public sealed class DisallowMultipleComponent : Attribute { }
    [AttributeUsage(AttributeTargets.Field)] public sealed class TooltipAttribute : Attribute { public TooltipAttribute(string tooltip) { } }
    [AttributeUsage(AttributeTargets.Field)] public sealed class TextAreaAttribute : Attribute { public TextAreaAttribute(int minLines, int maxLines) { } }

    /// <summary>The loop itself. Only the stand-in has this.</summary>
    public static class Player
    {
        internal static bool quit;
        static Action firstScene;
        static bool load;

        internal static void Guard(Action act)
        {
            // An exception in a script is logged, and the game goes on, as in Unity.
            try { act(); }
            catch (TargetInvocationException error) { Debug.LogException(error.InnerException); }
            catch (Exception error) { Debug.LogException(error); }
        }

        static void Initialize(RuntimeInitializeLoadType when)
        {
            foreach (Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                if (assembly.IsDynamic || assembly.GetName().Name.StartsWith("System")) continue;
                foreach (Type type in assembly.GetTypes())
                    foreach (MethodInfo method in type.GetMethods(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic))
                        if (method.GetCustomAttribute<RuntimeInitializeOnLoadMethodAttribute>()?.loadType == when) Guard(() => method.Invoke(null, null));
            }
        }

        static IEnumerable<MonoBehaviour> Scripts()
        {
            return Object.All.OfType<MonoBehaviour>().Where(one => one.enabled)
                .OrderBy(one => one.GetType().GetCustomAttribute<DefaultExecutionOrder>()?.order ?? 0).ToList();
        }

        internal static void LoadFirst() { load = true; }

        static void LoadNow()
        {
            load = false;
            foreach (GameObject one in Object.All.OfType<GameObject>().Where(one => !one.keep).ToList()) Object.Destroy(one);
            firstScene();
        }

        /// <summary>Runs until the game quits, or for some frames if nobody plays it.</summary>
        public static int Run(Action scene, int frames)
        {
            firstScene = scene;
            Initialize(RuntimeInitializeLoadType.SubsystemRegistration);
            Initialize(RuntimeInitializeLoadType.BeforeSceneLoad);
            scene();
            Initialize(RuntimeInitializeLoadType.AfterSceneLoad);
            while (!quit && (Playing || Time.frameCount < frames))
            {
                if (load) LoadNow();
                Time.frameCount++;
                foreach (MonoBehaviour one in Scripts())
                    if (!one.started) { one.started = true; one.Tell("Start"); }
                BeforeUpdate?.Invoke();
                foreach (MonoBehaviour one in Scripts()) one.Tell("Update");
                foreach (MonoBehaviour one in Scripts()) one.Run(false);
                if (!Application.isBatchMode)
                    foreach (MonoBehaviour one in Scripts()) one.Run(true);
            }
            foreach (Object one in Object.All.OfType<GameObject>().ToList()) Object.Destroy(one);
            return Time.frameCount;
        }

        static bool Playing { get { return Object.All.OfType<GameObject>().Any(one => one.name == "Playtester"); } }
        public static event Action BeforeUpdate;
    }
}

namespace UnityEngine.Scripting
{
    public class PreserveAttribute : Attribute { }
    [AttributeUsage(AttributeTargets.Assembly)] public sealed class AlwaysLinkAssemblyAttribute : Attribute { }
}

namespace UnityEngine.Rendering { public enum GraphicsDeviceType { Null = 4, OpenGLCore = 17 } }

namespace UnityEngine.SceneManagement
{
    public struct Scene { public Scene(string name) { this.name = name; } public string name { get; } public bool IsValid() { return name != null; } }

    public static class SceneManager
    {
        public static int Loads { get; private set; }
        public static Scene GetActiveScene() { return new Scene("Main"); }
        public static void LoadScene(int sceneBuildIndex) { Loads++; Player.LoadFirst(); }
    }
}

namespace UnityEngine.Events
{
    public class UnityEvent
    {
        event Action Calls;
        public void AddListener(Action call) { Calls += call; }
        public void Invoke() { Calls?.Invoke(); }
    }
}
