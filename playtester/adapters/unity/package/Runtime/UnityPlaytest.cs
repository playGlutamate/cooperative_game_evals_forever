// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.Scripting;

// Without this, a build may leave out the whole assembly, because no scene and no script of the game points to it.
[assembly: AlwaysLinkAssembly]
[assembly: InternalsVisibleTo("Playtester.InputSystem")]
[assembly: InternalsVisibleTo("Playtester.UI")]

namespace Playtester
{
    /// <summary>
    /// Lets an agent play a Unity game. It starts by itself when the playtester command has started the game, and otherwise it
    /// does nothing: no object, no connection. To name your actions and texts, call UnityPlaytest.Describe.
    /// </summary>
    public static class UnityPlaytest
    {
        /// <summary>One frame is this much game time, however long the computer needs for it.</summary>
        internal const float Step = 1f / 60;

        static readonly List<Action<Playtest>> descriptions = new List<Action<Playtest>>();
        static readonly List<Action<VirtualInput>> devices = new List<Action<VirtualInput>>();

        /// <summary>True while an agent plays. A game may skip its login or its adverts then.</summary>
        public static bool IsPlaying { get { return Input != null; } }

        /// <summary>What the agent holds, or null if no agent plays.</summary>
        public static VirtualInput Input { get; internal set; }

        /// <summary>What Unity's older input makes of it. Null if no agent plays.</summary>
        public static InputNames Names { get; internal set; }

        /// <summary>What is written on the screen, if a part that knows about user interfaces is there.</summary>
        internal static Func<Picture, string> ScreenText;

        /// <summary>
        /// Names your actions, texts and how to start again. Call it before the first frame has ended: in Awake or Start, or in
        /// a method with [RuntimeInitializeOnLoadMethod]. The function runs only if an agent plays.
        /// </summary>
        public static void Describe(Action<Playtest> description)
        {
            if (Runner.Greeted) Debug.LogWarning("playtester: Describe came after the first frame, which is too late. Call it in Awake or Start.");
            else descriptions.Add(description);
        }

        /// <summary>For play.OnReset, if your game keeps nothing outside its scenes: loads the first scene again.</summary>
        public static void LoadFirstScene()
        {
            Time.timeScale = 1;
            SceneManager.LoadScene(0);
        }

        internal static void AddDevice(Action<VirtualInput> tell) { devices.Add(tell); }
        internal static void SetScreenText(Func<Picture, string> text) { ScreenText = text; }

        internal static void Tell(Playtest play)
        {
            foreach (Action<Playtest> description in descriptions) description(play);
        }

        internal static void TellDevices(VirtualInput input)
        {
            foreach (Action<VirtualInput> tell in devices) tell(input);
        }

        // In the editor, what is static may live on from the last time somebody pressed Play.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Forget()
        {
            descriptions.Clear();
            devices.Clear();
            Input = null;
            Names = null;
            ScreenText = null;
            Runner.Greeted = false;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Begin()
        {
            string address = Environment.GetEnvironmentVariable("PLAYTESTER_ADDRESS");
            string token = Environment.GetEnvironmentVariable("PLAYTESTER_TOKEN");
#if UNITY_EDITOR
            // The menu Playtester > Connect leaves them here, for this one time.
            if (string.IsNullOrEmpty(address))
            {
                address = UnityEditor.SessionState.GetString(EditorAddress, "");
                token = UnityEditor.SessionState.GetString(EditorToken, "");
            }
            UnityEditor.SessionState.EraseString(EditorAddress);
            UnityEditor.SessionState.EraseString(EditorToken);
#endif
            if (string.IsNullOrEmpty(address)) return;
            var holder = new GameObject("Playtester");
            UnityEngine.Object.DontDestroyOnLoad(holder);
            holder.AddComponent<Runner>().Begin(address, token);
        }

#if UNITY_EDITOR
        public const string EditorAddress = "Playtester.Address", EditorToken = "Playtester.Token";
#endif
    }
}
