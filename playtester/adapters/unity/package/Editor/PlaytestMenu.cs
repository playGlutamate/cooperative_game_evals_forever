// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Playtester
{
    /// <summary>The menu Playtester: play in the editor, without a build.</summary>
    static class PlaytestMenu
    {
        const string File = ".playtester/connect.json";

        [MenuItem("Playtester/Connect and Play")]
        static void Connect()
        {
            string path = Find(Directory.GetCurrentDirectory());
            if (path == null)
            {
                EditorUtility.DisplayDialog("Playtester", "Nobody is waiting for the game. In a terminal, in the folder of this "
                    + "project, type\n\nplaytester play --listen\n\nand then choose this again.", "OK");
                return;
            }
            Dictionary<string, object> values = null;
            try
            {
                values = Json.Read(System.IO.File.ReadAllText(path)) as Dictionary<string, object>;
            }
            catch (System.Exception error) when (error is JsonException || error is IOException)
            {
                Debug.LogError("playtester: " + path + " cannot be read: " + error.Message);
            }
            if (values == null || !(values.TryGetValue("address", out object address) && address is string where)) return;
            SessionState.SetString(UnityPlaytest.EditorAddress, where);
            SessionState.SetString(UnityPlaytest.EditorToken, values.TryGetValue("token", out object token) ? token as string ?? "" : "");
            EditorApplication.isPlaying = true;
        }

        [MenuItem("Playtester/Connect and Play", true)]
        static bool CanConnect() { return !EditorApplication.isPlayingOrWillChangePlaymode; }

        [MenuItem("Playtester/Build for a Playtest")]
        static void Build() { PlaytestBuild.Make(PlaytestBuild.ThisMachine(), null); }

        // The Unity project may be in a folder of the repository, and playtester.toml above it.
        static string Find(string folder)
        {
            for (DirectoryInfo at = new DirectoryInfo(folder); at != null; at = at.Parent)
            {
                string path = Path.Combine(at.FullName, File);
                if (System.IO.File.Exists(path)) return path;
                if (Directory.Exists(Path.Combine(at.FullName, ".git"))) return null;
            }
            return null;
        }
    }
}
