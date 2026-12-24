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

    /// <summary>With several players, the function gets the name of the one who acts first, and `only` may list those who
    /// have this action.</summary>
    public static void Action(string name, string description, Callable function, Dictionary arguments = null, params string[] only) =>
        Autoload?.Call("action", name, description, function, arguments ?? new Dictionary(), Names(only));

    /// <summary>For a game for several. Call it in the first scene.</summary>
    public static void Players(params string[] names) => Autoload?.Call("players", Names(names));

    /// <summary>The same for a game on one keyboard: for each player, a list of their actions in the Input Map.</summary>
    public static void Players(Dictionary inputs) => Autoload?.Call("players", inputs);

    /// <summary>Only for a game with turns: a function that returns the name of the one who may act now.</summary>
    public static void Turn(Callable function) => Autoload?.Call("turn", function);

    public static bool Pictures
    {
        set => Autoload?.Set("pictures", value);
    }

    private static Godot.Collections.Array Names(string[] names) => new Godot.Collections.Array(System.Array.ConvertAll(names, n => (Variant)n));

    public static void RemoveAction(string name) => Autoload?.Call("remove_action", name);

    public static void Controls(params string[] names) => Autoload?.Call("controls", Names(names));

    public static void Describe(Callable function) => Autoload?.Call("describe", function);

    public static void State(Callable function) => Autoload?.Call("state", function);

    public static void Event(string text, string player = "") => Autoload?.Call("event", text, player);

    public static void OnReset(Callable function) => Autoload?.Call("on_reset", function);

    public static void Won(string text = "", string player = "") => Autoload?.Call("won", text, player);

    public static void Lost(string text = "", string player = "") => Autoload?.Call("lost", text, player);

    public static void Over(string text = "", string player = "") => Autoload?.Call("over", text, player);

    /// <summary>Return this from an action's function: `return Playtester.Refuse("There is a wall.");`</summary>
    public static Variant Refuse(string reason) => Autoload?.Call("refuse", reason) ?? default;
}
