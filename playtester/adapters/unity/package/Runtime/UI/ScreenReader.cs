// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Scripting;
using UnityEngine.UI;

[assembly: AlwaysLinkAssembly]

namespace Playtester
{
    /// <summary>
    /// What an agent needs in games with buttons and text fields (uGUI and TextMeshPro): its mouse works on them, it can type,
    /// and it reads what is written on the screen.
    /// </summary>
    static class ScreenReader
    {
        const int MostLines = 60;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Begin()
        {
            if (!UnityPlaytest.IsPlaying) return;
            UnityPlaytest.SetScreenText(Read);
            UnityPlaytest.AddDevice(Tell);
        }

        static void Tell(VirtualInput input)
        {
            EventSystem system = EventSystem.current;
            if (system == null) return;
#if ENABLE_LEGACY_INPUT_MANAGER
            // The module for the older input asks a BaseInput, which can be replaced. The newer one has the agent's devices already.
            if (system.currentInputModule is StandaloneInputModule module && !(module.inputOverride is AgentInput))
                module.inputOverride = module.gameObject.AddComponent<AgentInput>();
#endif
            if (input.Typed.Length > 0) Type(system.currentSelectedGameObject, input);
        }

        // Text fields take their letters from events of the operating system, which an agent does not have.
        static void Type(GameObject field, VirtualInput input)
        {
            if (field == null) return;
            foreach (char letter in input.Typed)
            {
                var typed = new Event { type = EventType.KeyDown, character = letter };
                if (field.TryGetComponent(out InputField old) && old.isFocused)
                {
                    old.ProcessEvent(typed);
                    old.ForceLabelUpdate();
                    input.Reads++;
                }
#if PLAYTESTER_TMP
                if (field.TryGetComponent(out TMPro.TMP_InputField newer) && newer.isFocused)
                {
                    newer.ProcessEvent(typed);
                    newer.ForceLabelUpdate();
                    input.Reads++;
                }
#endif
            }
        }

        /// <summary>Every text that can be seen, with its place in the picture. What can be clicked says so.</summary>
        static string Read(Picture seen)
        {
            var lines = new List<string>();
            foreach (Text one in Resources.FindObjectsOfTypeAll<Text>()) Add(lines, one, one.text, seen);
#if PLAYTESTER_TMP
            foreach (TMPro.TextMeshProUGUI one in Resources.FindObjectsOfTypeAll<TMPro.TextMeshProUGUI>()) Add(lines, one, one.text, seen);
#endif
            if (lines.Count == 0) return null;
            lines.Sort(string.CompareOrdinal);
            var text = new StringBuilder("Written on the screen:");
            for (int i = 0; i < lines.Count && i < MostLines; i++) text.Append("\n- ").Append(lines[i].Substring(lines[i].IndexOf('\t') + 1));
            return text.ToString();
        }

        static void Add(List<string> lines, Graphic graphic, string text, Picture seen)
        {
            if (string.IsNullOrWhiteSpace(text) || !graphic.isActiveAndEnabled || !graphic.gameObject.scene.IsValid()
                || graphic.color.a < 0.05f || graphic.canvas == null) return;
            foreach (CanvasGroup group in graphic.GetComponentsInParent<CanvasGroup>())
                if (group.alpha < 0.05f) return;
            Canvas canvas = graphic.canvas.rootCanvas;
            Camera camera = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
            RectTransform box = graphic.rectTransform;
            Vector2 middle = RectTransformUtility.WorldToScreenPoint(camera, box.TransformPoint(box.rect.center));
            if (middle.x < 0 || middle.y < 0 || middle.x >= Screen.width || middle.y >= Screen.height) return;
            float scale = seen == null ? 1 : Mathf.Min(1, (float)Picture.LongestSide / Mathf.Max(seen.Width, seen.Height));
            int x = (int)(middle.x * scale), y = (int)((Screen.height - middle.y) * scale);
            Selectable button = graphic.GetComponentInParent<Selectable>();
            string kind = button == null ? "" : button.IsInteractable() ? ", can be clicked" : ", cannot be clicked now";
            // The part before the tab is only for the order: from top to bottom, then from left to right.
            lines.Add(y.ToString("D5") + x.ToString("D5") + "\t\"" + text.Trim().Replace("\n", " ") + "\" at " + x + ", " + y + kind);
        }
    }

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
