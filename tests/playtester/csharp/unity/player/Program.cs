// Starts the stand-in for Unity with one of two scenes.
using System;
using UnityEngine;

static class Program
{
    static int Main(string[] arguments)
    {
        // Assemblies are loaded late in .NET. In a Unity build all of them are there from the start.
        foreach (string file in System.IO.Directory.GetFiles(AppContext.BaseDirectory, "*.dll"))
            System.Reflection.Assembly.LoadFrom(file);
        Application.isBatchMode = Array.IndexOf(arguments, "-batchmode") >= 0;
        Texture2D.TheScreen = (width, height) =>
        {
            // The lowest rows are red. A picture must have them at its bottom.
            var pixels = new byte[width * height * 4];
            for (int i = 0; i < pixels.Length; i += 4) pixels[i] = (byte)(i < pixels.Length / 4 ? 255 : 10);
            return pixels;
        };
        Action scene = arguments.Length > 0 && arguments[0] == "fireflies"
            ? () => new GameObject("Fireflies").AddComponent<FirefliesGame>()
            : (Action)Probe.Scene;
        Console.WriteLine("frames " + Player.Run(scene, 5));
        Console.WriteLine(GameObject.Find("Playtester") == null ? "no playtester" : "playtester");
        return 0;
    }
}
