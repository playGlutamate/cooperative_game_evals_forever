// See ../README.md. The members of UnityEditor that the package uses. They do nothing.
using System;

namespace UnityEditor
{
    public static class EditorApplication
    {
        public delegate void CallbackFunction();
        public static CallbackFunction update;
        public static bool isPaused { get; set; }
        public static bool isPlaying { get; set; }
        public static bool isPlayingOrWillChangePlaymode { get { return isPlaying; } }
        public static void Exit(int returnValue) { }
    }

    public static class SessionState
    {
        public static void SetString(string key, string value) { }
        public static string GetString(string key, string defaultValue) { return defaultValue; }
        public static void EraseString(string key) { }
    }

    [AttributeUsage(AttributeTargets.Method)]
    public sealed class MenuItem : Attribute { public MenuItem(string itemName) { } public MenuItem(string itemName, bool isValidateFunction) { } }
    public static class EditorUtility { public static bool DisplayDialog(string title, string message, string ok) { return true; } }
    public enum BuildTarget { StandaloneOSX = 2, StandaloneWindows64 = 19, StandaloneLinux64 = 24 }
    public enum BuildTargetGroup { Standalone = 1 }
    [Flags] public enum BuildOptions { None = 0, Development = 1 }
    public struct BuildPlayerOptions
    {
        public string[] scenes { get; set; }
        public string locationPathName { get; set; }
        public BuildTarget target { get; set; }
        public BuildTargetGroup targetGroup { get; set; }
        public BuildOptions options { get; set; }
    }
    public static class BuildPipeline
    {
        public static bool IsBuildTargetSupported(BuildTargetGroup buildTargetGroup, BuildTarget target) { return true; }
        public static Build.Reporting.BuildReport BuildPlayer(BuildPlayerOptions options) { return new Build.Reporting.BuildReport(); }
    }
    public class EditorBuildSettingsScene { public bool enabled { get; set; } public string path { get; set; } }
    public static class EditorBuildSettings { public static EditorBuildSettingsScene[] scenes { get; set; } = new EditorBuildSettingsScene[0]; }
}

namespace UnityEditor.Build.Reporting
{
    public enum BuildResult { Unknown, Succeeded, Failed, Cancelled }
    public struct BuildSummary { public BuildResult result { get { return BuildResult.Unknown; } } }
    public sealed class BuildReport : UnityEngine.Object { public BuildSummary summary { get { return default; } } }
}
