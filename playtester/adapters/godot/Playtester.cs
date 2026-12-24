// The same calls as in GDScript, for games written in C#. They do nothing unless an agent plays the game.
using Godot;
using Godot.Collections;

/// <example>
/// Playtester.About = "Plant ten seeds before the sun rises.";
/// Playtester.Action("plant", "Plant a seed", Callable.From((string kind) =&gt; Plant(kind)),
///     new Dictionary { ["kind"] = new Godot.Collections.Array { "rose", "tulip" } });
/// Playtester.Describe(Callable.From(() =&gt; $"You have {_seeds} seeds."));
/// </example>
public static class Playtester
{
    private static Node Autoload => ((SceneTree)Engine.GetMainLoop()).Root.GetNodeOrNull("Playtester");

    public static bool IsActive => Autoload?.Call("is_active").AsBool() ?? false;

    public static string About
    {
        set => Autoload?.Set("about", value);
    }

    public static double Settle
    {
        set => Autoload?.Set("settle", value);
    }

    public static void Action(string name, string description, Callable function, Dictionary arguments = null) =>
        Autoload?.Call("action", name, description, function, arguments ?? new Dictionary());

    public static void RemoveAction(string name) => Autoload?.Call("remove_action", name);

    public static void Controls(params string[] names) => Autoload?.Call("controls", new Godot.Collections.Array(System.Array.ConvertAll(names, n => (Variant)n)));

    public static void Describe(Callable function) => Autoload?.Call("describe", function);

    public static void State(Callable function) => Autoload?.Call("state", function);

    public static void Event(string text) => Autoload?.Call("event", text);

    public static void OnReset(Callable function) => Autoload?.Call("on_reset", function);

    public static void Won(string text = "") => Autoload?.Call("won", text);

    public static void Lost(string text = "") => Autoload?.Call("lost", text);

    public static void Over(string text = "") => Autoload?.Call("over", text);

    /// <summary>Return this from an action's function: `return Playtester.Refuse("There is a wall.");`</summary>
    public static Variant Refuse(string reason) => Autoload?.Call("refuse", reason) ?? default;
}
