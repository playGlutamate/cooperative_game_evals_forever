// See ../README.md.
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace TMPro
{
    public class TextMeshProUGUI : Graphic { public string text { get; set; } = ""; }

    public class TMP_InputField : Selectable
    {
        public string text { get; set; } = "";
        public bool isFocused { get { return EventSystem.current.currentSelectedGameObject == gameObject; } }
        public void ProcessEvent(Event e) { text += e.character; }
        public void ForceLabelUpdate() { }
    }
}
