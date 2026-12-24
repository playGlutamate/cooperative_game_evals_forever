"""Keeps the Unity package whole: `python .github/sync_unity_package.py`, or with --check to change nothing.

Unity installs one folder of this repository, so that folder needs its own copy of the shared C# files. And in a
package that comes from Git, Unity ignores every file without a .meta file beside it. Its number must never change
once a scene points to it, so it is made from the file's name.
"""

import hashlib
import sys
from pathlib import Path

ADAPTERS = Path(__file__).parent.parent / "playtester" / "adapters"
PACKAGE = ADAPTERS / "unity" / "package"
SCENE = PACKAGE / "Samples~" / "Fireflies" / "Fireflies.unity"
GAME = PACKAGE / "Samples~" / "Fireflies" / "FirefliesGame.cs"

PLAIN = "  externalObjects: {}\n"
END = "  userData: \n  assetBundleName: \n  assetBundleVariant: \n"
IMPORTERS = {
    ".cs": "MonoImporter:\n"
    + PLAIN
    + "  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n",
    ".asmdef": "AssemblyDefinitionImporter:\n" + PLAIN,
    ".json": "PackageManifestImporter:\n" + PLAIN,
    ".md": "TextScriptImporter:\n" + PLAIN,
}


def number(path: Path) -> str:
    return hashlib.md5(f"playtester/{path.relative_to(PACKAGE).as_posix()}".encode()).hexdigest()


def meta(path: Path) -> str:
    if path.is_dir():
        kind = "folderAsset: yes\nDefaultImporter:\n" + PLAIN
    else:
        kind = IMPORTERS.get(path.suffix, "DefaultImporter:\n" + PLAIN)
    return f"fileFormatVersion: 2\nguid: {number(path)}\n{kind}{END}"


def wanted() -> dict[Path, str]:
    """Every file that is made from others, with its text."""
    files = {
        PACKAGE / "Runtime" / "Core" / source.name: source.read_text(encoding="utf-8")
        for source in sorted((ADAPTERS / "csharp").glob("*.cs"))
    }
    files[PACKAGE / "README.md"] = (ADAPTERS / "unity" / "README.md").read_text(encoding="utf-8")
    files[PACKAGE / "LICENSE.md"] = (ADAPTERS.parent / "LICENSE").read_text(encoding="utf-8")
    real = {path for path in PACKAGE.rglob("*") if path.suffix != ".meta"}
    for path in sorted(real | set(files) | {PACKAGE / "Runtime" / "Core"}):
        # Unity never looks into a folder whose name ends with ~, but copies what is below it
        if path.name != "Samples~":
            files[path.with_name(path.name + ".meta")] = meta(path)
    scene = SCENE.read_text(encoding="utf-8").splitlines(keepends=True)
    script = f"  m_Script: {{fileID: 11500000, guid: {number(GAME)}, type: 3}}\n"
    files[SCENE] = "".join(script if line.startswith("  m_Script:") else line for line in scene)
    return files


def main(arguments: list[str]) -> int:
    files = wanted()
    wrong = [p for p, text in files.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    wrong += [path for path in PACKAGE.rglob("*.meta") if path not in files]
    if "--check" in arguments:
        for path in wrong:
            print(f"out of date: {path}")
        return 1 if wrong else 0
    for path in wrong:
        if path in files:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[path], encoding="utf-8", newline="\n")
        else:
            path.unlink()
        print(path.relative_to(PACKAGE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
