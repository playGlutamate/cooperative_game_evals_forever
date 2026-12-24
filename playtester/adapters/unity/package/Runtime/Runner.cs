// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Playtester
{
    /// <summary>Stands behind the game while an agent plays: it holds the frames, and is the bridge to the session.</summary>
    [DefaultExecutionOrder(-32000)]
    [AddComponentMenu("")]
    sealed class Runner : MonoBehaviour, IEngine
    {
        internal static bool Greeted;

        readonly Playtest play = new Playtest();
        Session session;
        Texture2D texture;
        MouseMessages mouseMessages;
        bool canSee;

        internal void Begin(string address, string token)
        {
            // Without a graphics card (-nographics) nothing is drawn, and Unity never says that a frame has ended.
            canSee = SystemInfo.graphicsDeviceType != GraphicsDeviceType.Null && !Application.isBatchMode;
            Application.runInBackground = true;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            AudioListener.volume = 0;
            Application.logMessageReceivedThreaded += Hear;
            Application.quitting += Closes;
            UnityPlaytest.Input = play.Input;
            UnityPlaytest.Names = new InputNames(play.Input, ProjectAxes());
            mouseMessages = new MouseMessages(play.Input);
            session = Session.Start(play, this, address, token);
            if (session != null) StartCoroutine(Frames());
        }

        // The game is started in the project's folder, by the editor and by the playtester command alike.
        static string ProjectAxes()
        {
            try
            {
                const string file = "ProjectSettings/InputManager.asset";
                return File.Exists(file) ? File.ReadAllText(file) : null;
            }
            catch (Exception)
            {
                return null; // the axes of a new project are a good guess
            }
        }

        void Update()
        {
            // From here on, Unity counts the same time for each frame. A game may have changed it.
            Time.captureDeltaTime = UnityPlaytest.Step;
            // A development build shows errors over the game. They are in the report, and the player should see the game.
            if (Debug.developerConsoleVisible) Debug.developerConsoleVisible = false;
            UnityPlaytest.Names.NextFrame(UnityPlaytest.Step);
            mouseMessages.Send();
        }

        IEnumerator Frames()
        {
            var end = new WaitForEndOfFrame();
            yield return null; // the first scene has run its Awake and Start by now
            Describe();
            while (!session.Ended)
            {
                if (canSee) yield return end;
                else yield return null;
                session.FrameDone(UnityPlaytest.Step);
                Greeted = true;
#if UNITY_EDITOR
                if (session.Waiting && !Application.isBatchMode)
                {
                    PauseEditor();
                    yield return null;
                    UnityPlaytest.TellDevices(play.Input);
                    continue;
                }
#endif
                // The whole game waits here: this is its main thread.
                while (session.Waiting) session.Serve(-1);
                UnityPlaytest.TellDevices(play.Input);
            }
        }

        void Describe()
        {
            try
            {
                UnityPlaytest.Tell(play);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
            }
            if (play.Text == null && UnityPlaytest.ScreenText != null) play.Text = () => UnityPlaytest.ScreenText(session.Seen);
            Func<IDictionary<string, object>> own = play.State;
            play.State = () =>
            {
                // The report is easier to read if it says where in the game something happened.
                IDictionary<string, object> state = own == null ? null : own();
                var all = state == null ? new Dictionary<string, object>() : new Dictionary<string, object>(state);
                if (!all.ContainsKey("scene")) all["scene"] = SceneManager.GetActiveScene().name;
                return all;
            };
        }

#if UNITY_EDITOR
        // Waiting on the main thread would freeze the whole editor. Its own pause button does the same and lets a person look round.
        void PauseEditor()
        {
            UnityEditor.EditorApplication.isPaused = true;
            UnityEditor.EditorApplication.update += ServeWhilePaused;
        }

        void ServeWhilePaused()
        {
            if (session != null && session.Waiting) session.Serve(0);
            if (session != null && session.Waiting) return;
            UnityEditor.EditorApplication.update -= ServeWhilePaused;
            UnityEditor.EditorApplication.isPaused = false;
        }
#endif

        void Hear(string message, string trace, LogType type)
        {
            if (type == LogType.Log || type == LogType.Warning) return;
            play.Problem(string.IsNullOrEmpty(trace) ? message : message + "\n" + trace.TrimEnd());
        }

        void Closes()
        {
            if (session != null) session.GameCloses();
        }

        void OnDestroy()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.update -= ServeWhilePaused;
#endif
            Application.logMessageReceivedThreaded -= Hear;
            Application.quitting -= Closes;
            Time.captureDeltaTime = 0;
            if (session != null) session.Dispose();
        }

        public string Name { get { return "unity " + Application.unityVersion; } }
        public string GameName { get { return Application.productName; } }
        public string GameVersion { get { return Application.version; } }
        public bool CanSee { get { return canSee; } }
        public bool HasMouse { get { return true; } }
        public bool HasPad { get { return true; } }
        public bool HasKey(string key) { return UnityKeys.Has(key); }

        public string NobodyLooked
        {
            get
            {
                return "The agent pressed a control, but the game did not ask for the keyboard, mouse or gamepad through playtester. "
                       + "If your scripts are in an assembly definition, add Playtester.Input to its references. Scripts that write "
                       + "UnityEngine.Input in full, and compiled plugins, are not heard.";
            }
        }

        public Picture Look()
        {
            int width = Screen.width, height = Screen.height;
            if (texture == null || texture.width != width || texture.height != height)
            {
                if (texture != null) Destroy(texture);
                texture = new Texture2D(width, height, TextureFormat.RGBA32, false);
            }
            texture.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
            return Picture.FromRgba(width, height, texture.GetRawTextureData(), true);
        }

        public void Log(string message) { Debug.Log(message); }

        public void Quit()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }
    }
}
