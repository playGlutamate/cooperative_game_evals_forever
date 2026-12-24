// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Playtester
{
    /// <summary>
    /// Makes a build to play. The playtester command calls it, and so can you:
    /// Unity -batchmode -quit -projectPath . -executeMethod Playtester.PlaytestBuild.FromCommandLine -playtesterTarget linux
    /// </summary>
    public static class PlaytestBuild
    {
        /// <summary>Relative to the project. Git ignores .playtester/, and Unity ignores folders that start with a dot.</summary>
        const string Folder = ".playtester/build";

        public static void FromCommandLine()
        {
            BuildTarget target = ThisMachine();
            switch (Argument("-playtesterTarget"))
            {
                case "linux": target = BuildTarget.StandaloneLinux64; break;
                case "windows": target = BuildTarget.StandaloneWindows64; break;
                case "mac": target = BuildTarget.StandaloneOSX; break;
            }
            bool made = Make(target, Argument("-playtesterOutput"));
            if (Application.isBatchMode) EditorApplication.Exit(made ? 0 : 1);
        }

        public static BuildTarget ThisMachine()
        {
            switch (Application.platform)
            {
                case RuntimePlatform.WindowsEditor: return BuildTarget.StandaloneWindows64;
                case RuntimePlatform.OSXEditor: return BuildTarget.StandaloneOSX;
                default: return BuildTarget.StandaloneLinux64;
            }
        }

        /// <summary>Builds the scenes of the build settings. True if all went well.</summary>
        public static bool Make(BuildTarget target, string output)
        {
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone, target))
            {
                Debug.LogError("playtester: this Unity cannot build for " + target + ". In Unity Hub, open Installs, choose Add modules for "
                               + "Unity " + Application.unityVersion + ", and add its Build Support.");
                return false;
            }
            string[] scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled).Select(scene => scene.path).ToArray();
            if (scenes.Length == 0)
            {
                Debug.LogError("playtester: no scene is in the build settings. Open File > Build Settings (or Build Profiles) and add your "
                               + "first scene.");
                return false;
            }
            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = string.IsNullOrEmpty(output) ? Path.Combine(Folder, target.ToString(), "Game" + Ending(target)) : output,
                target = target,
                targetGroup = BuildTargetGroup.Standalone,
                // A development build names the file and line of an error, which is what the report wants.
                options = BuildOptions.Development,
            };
            BuildReport report = BuildPipeline.BuildPlayer(options);
            bool made = report.summary.result == BuildResult.Succeeded;
            if (made) Debug.Log("playtester: built " + options.locationPathName);
            else Debug.LogError("playtester: the build failed. The errors are above.");
            return made;
        }

        static string Ending(BuildTarget target)
        {
            return target == BuildTarget.StandaloneWindows64 ? ".exe" : target == BuildTarget.StandaloneOSX ? ".app" : ".x86_64";
        }

        static string Argument(string name)
        {
            string[] all = Environment.GetCommandLineArgs();
            int at = Array.IndexOf(all, name);
            return at >= 0 && at + 1 < all.Length ? all[at + 1] : null;
        }
    }
}
