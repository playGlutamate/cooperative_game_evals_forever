// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using UnityEngine;
using UnityEngine.EventSystems;

namespace Playtester
{
#if ENABLE_LEGACY_INPUT_MANAGER
    /// <summary>The agent's mouse and keys for Unity's StandaloneInputModule.</summary>
    [AddComponentMenu("")]
    sealed class AgentInput : BaseInput
    {
        static VirtualInput Agent { get { return UnityPlaytest.Input; } }

        static string Button(int number)
        {
            return number >= 0 && number < VirtualInput.MouseButtons.Length ? VirtualInput.MouseButtons[number] : "";
        }

        public override bool mousePresent { get { return true; } }
        public override bool touchSupported { get { return false; } }
        public override int touchCount { get { return 0; } }
        public override bool GetMouseButton(int button) { return Agent.Mouse(Button(button)); }
        public override bool GetMouseButtonDown(int button) { return Agent.MousePressed(Button(button)); }
        public override bool GetMouseButtonUp(int button) { return Agent.MouseReleased(Button(button)); }
        public override Vector2 mousePosition { get { return new Vector2(Agent.MouseX, Screen.height - Agent.MouseY); } }
        public override Vector2 mouseScrollDelta { get { return new Vector2(Agent.ScrolledRight, -Agent.ScrolledDown); } }
        public override float GetAxisRaw(string axisName) { return UnityPlaytest.Names.GetAxis(axisName, true); }
        public override bool GetButtonDown(string buttonName) { return UnityPlaytest.Names.ButtonPressed(buttonName); }
    }
#endif
}
