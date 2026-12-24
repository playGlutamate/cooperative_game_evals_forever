// See ../README.md. uGUI: texts, buttons, and the module that turns the mouse into clicks.
using System.Linq;

namespace UnityEngine
{
    public enum RenderMode { ScreenSpaceOverlay, ScreenSpaceCamera, WorldSpace }
    public sealed class Canvas : Behaviour { public Canvas rootCanvas { get { return this; } } public RenderMode renderMode { get; set; } public Camera worldCamera { get; set; } }
    public sealed class CanvasGroup : Behaviour { public float alpha { get; set; } = 1; }
    public static class RectTransformUtility { public static Vector2 WorldToScreenPoint(Camera cam, Vector3 worldPoint) { return worldPoint; } }
}

namespace UnityEngine.EventSystems
{
    public class UIBehaviour : MonoBehaviour { }
    public class BaseInput : UIBehaviour
    {
        public virtual bool mousePresent { get { return Input.mousePresent; } }
        public virtual bool touchSupported { get { return false; } }
        public virtual int touchCount { get { return 0; } }
        public virtual bool GetMouseButton(int button) { return Input.GetMouseButton(button); }
        public virtual bool GetMouseButtonDown(int button) { return Input.GetMouseButtonDown(button); }
        public virtual bool GetMouseButtonUp(int button) { return Input.GetMouseButtonUp(button); }
        public virtual Vector2 mousePosition { get { return Input.mousePosition; } }
        public virtual Vector2 mouseScrollDelta { get { return Input.mouseScrollDelta; } }
        public virtual float GetAxisRaw(string axisName) { return Input.GetAxisRaw(axisName); }
        public virtual bool GetButtonDown(string buttonName) { return Input.GetButtonDown(buttonName); }
    }

    public abstract class BaseInputModule : UIBehaviour
    {
        BaseInput usual;
        public BaseInput inputOverride { get; set; }
        public BaseInput input { get { return inputOverride ?? (usual = usual ?? gameObject.AddComponent<BaseInput>()); } }
    }

    [DefaultExecutionOrder(-1000)] public class StandaloneInputModule : BaseInputModule
    {
        void Update()
        {
            input.GetAxisRaw("Horizontal");
            input.GetButtonDown("Submit");
            if (!input.GetMouseButtonDown(0)) return;
            Vector2 at = input.mousePosition;
            foreach (UI.Selectable one in Resources.FindObjectsOfTypeAll<UI.Selectable>().ToList())
                if (Mathf.Abs(one.transform.position.x - at.x) < 50 && Mathf.Abs(one.transform.position.y - at.y) < 20) one.Click();
        }
    }

    public class EventSystem : UIBehaviour
    {
        public static EventSystem current { get { return Resources.FindObjectsOfTypeAll<EventSystem>().FirstOrDefault(); } }
        public BaseInputModule currentInputModule { get { return GetComponent<BaseInputModule>(); } }
        public GameObject currentSelectedGameObject { get; private set; }
        public void SetSelectedGameObject(GameObject selected) { currentSelectedGameObject = selected; }
    }
}

namespace UnityEngine.UI
{
    public abstract class Graphic : EventSystems.UIBehaviour
    {
        public Color color { get; set; } = new Color(1, 1, 1);
        public Canvas canvas { get { return Resources.FindObjectsOfTypeAll<Canvas>().FirstOrDefault(); } }
        public RectTransform rectTransform { get { return new RectTransform { position = transform.position }; } }
    }

    public class Text : Graphic { public string text { get; set; } = ""; }

    public class Selectable : EventSystems.UIBehaviour
    {
        public bool interactable { get; set; } = true;
        public bool IsInteractable() { return interactable; }
        public virtual void Click() { EventSystems.EventSystem.current.SetSelectedGameObject(gameObject); }
    }

    public class Button : Selectable
    {
        public Events.UnityEvent onClick { get; } = new Events.UnityEvent();
        public override void Click() { base.Click(); if (interactable) onClick.Invoke(); }
    }

    public class InputField : Selectable
    {
        public string text { get; set; } = "";
        public bool isFocused { get { return EventSystems.EventSystem.current.currentSelectedGameObject == gameObject; } }
        public void ProcessEvent(Event e) { if (e.type == EventType.KeyDown) text += e.character; }
        public void ForceLabelUpdate() { }
    }
}
