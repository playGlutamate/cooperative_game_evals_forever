// Part of the playtester adapter. https://github.com/playglutamate/cooperative_game_evals_forever, Apache-2.0
#nullable disable
using UnityEngine;

namespace Playtester
{
    /// <summary>
    /// Unity itself calls OnMouseDown, OnMouseEnter and so on for the real mouse. This does the same for the agent's. Unity
    /// does it only with its older input, so this does too.
    /// </summary>
    sealed class MouseMessages
    {
#if !ENABLE_LEGACY_INPUT_MANAGER
        public MouseMessages(VirtualInput input) { }
        public void Send() { }
#else
        readonly VirtualInput input;
        GameObject over, down;

        public MouseMessages(VirtualInput input) { this.input = input; }

        public void Send()
        {
            GameObject now = Find();
            if (over != now)
            {
                Tell(over, "OnMouseExit");
                Tell(now, "OnMouseEnter");
                over = now;
            }
            Tell(over, "OnMouseOver");
            int reads = input.Reads; // these are our questions, not the game's
            bool pressed = input.MousePressed("left"), released = input.MouseReleased("left");
            input.Reads = reads;
            if (pressed)
            {
                down = now;
                Tell(down, "OnMouseDown");
            }
            else if (released)
            {
                Tell(down, "OnMouseUp");
                if (down == now) Tell(down, "OnMouseUpAsButton");
                down = null;
            }
            else Tell(down, "OnMouseDrag");
        }

        static void Tell(GameObject who, string message)
        {
            if (who != null) who.SendMessage(message, SendMessageOptions.DontRequireReceiver);
        }

        GameObject Find()
        {
            Camera camera = Camera.main;
            if (camera == null) return null;
            Ray ray = camera.ScreenPointToRay(new Vector3(input.MouseX, Screen.height - input.MouseY, 0));
#if PLAYTESTER_PHYSICS
            if (Physics.Raycast(ray, out RaycastHit hit, camera.farClipPlane, camera.eventMask))
                return hit.rigidbody != null ? hit.rigidbody.gameObject : hit.collider.gameObject;
#endif
#if PLAYTESTER_PHYSICS2D
            RaycastHit2D flat = Physics2D.GetRayIntersection(ray, camera.farClipPlane, camera.eventMask);
            if (flat.collider != null) return flat.rigidbody != null ? flat.rigidbody.gameObject : flat.collider.gameObject;
#endif
            return null;
        }
#endif
    }
}
