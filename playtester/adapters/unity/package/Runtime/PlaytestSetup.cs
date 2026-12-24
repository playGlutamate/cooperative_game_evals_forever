// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System;
using UnityEngine;
using UnityEngine.Events;

namespace Playtester
{
    /// <summary>
    /// For the first scene, if you would rather fill in fields than write code. Put it on any object. It does nothing unless
    /// an agent plays.
    /// </summary>
    [AddComponentMenu("Playtester/Playtest Setup")]
    [DisallowMultipleComponent]
    public sealed class PlaytestSetup : MonoBehaviour
    {
        [Serializable]
        public sealed class KeyAction
        {
            [Tooltip("One word, such as jump")] public string name = "jump";
            [Tooltip("What a player needs to know about it")] public string description = "Jump";
            [Tooltip("Such as space, up, a, or shift")] public string[] keys = { "space" };
            [Tooltip("How long the keys are held, in seconds")] public float seconds = 0.1f;
        }

        [Serializable]
        public sealed class EventAction
        {
            [Tooltip("One word, such as end_turn")] public string name = "end_turn";
            [Tooltip("What a player needs to know about it")] public string description = "End your turn";
            [Tooltip("The method of your game to call")] public UnityEvent call = new UnityEvent();
            [Tooltip("How long the game runs on before the player sees the result, in seconds")] public float seconds = 0.25f;
        }

        [Tooltip("What a player reads before the first move: the goal and the controls")]
        [TextArea(3, 8)] public string about = "";

        [Tooltip("Start again by loading the first scene. Leave it off if your game keeps things outside its scenes: then the whole "
                 + "program is started again, which takes longer but is always right")]
        public bool resetLoadsFirstScene;

        [Tooltip("Offer keyboard, mouse and gamepad as well as the actions below")]
        public bool alsoOfferControls = true;

        public KeyAction[] keyActions = new KeyAction[0];
        public EventAction[] eventActions = new EventAction[0];

        void Awake()
        {
            // The first scene may be loaded again. What was said counts from the first time.
            if (UnityPlaytest.IsPlaying && !Runner.Greeted) UnityPlaytest.Describe(Fill);
        }

        void Fill(Playtest play)
        {
            if (!string.IsNullOrEmpty(about)) play.About = about;
            if (resetLoadsFirstScene) play.OnReset(UnityPlaytest.LoadFirstScene);
            play.Controls = alsoOfferControls || keyActions.Length + eventActions.Length == 0;
            foreach (KeyAction one in keyActions) play.Keys(one.name, one.description, one.seconds, one.keys);
            foreach (EventAction one in eventActions) play.Action(one.name, one.description, one.call.Invoke).Lasts(one.seconds);
        }
    }
}
