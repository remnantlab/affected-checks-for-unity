"""A Unity project as files and what each one can reach."""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import csharp

_GUID = re.compile(rb'guid[\W]{1,6}([0-9a-f]{32})')      # guid: in YAML, guid= in UXML, \"guid\":\" in a graph
_CLASS = re.compile(rb"\bclass: ([^\s,}]+)")             # what [SerializeReference] holds is stored by name
# Files that hold GUIDs without being YAML.
_TEXT = (".meta", ".uxml", ".uss", ".tss", ".shadergraph", ".shadersubgraph", ".inputactions")
# A script that says one of these may read any file the pattern matches: the exact one is known only at run time.
_LOADERS = {
    "streamingAssetsPath": re.compile(r"(^|/)StreamingAssets/"),
    "Resources": re.compile(r"(^|/)Resources/"),
    "LoadScene": re.compile(r"\.unity$"),
    "LoadSceneAsync": re.compile(r"\.unity$"),
    "OpenScene": re.compile(r"\.unity$"),
    "EditorSceneManager": re.compile(r"\.unity$"),
    "Addressables": re.compile(r"^Assets/"),
    "AssetReference": re.compile(r"^Assets/"),
    "AssetBundle": re.compile(r"^Assets/"),
    "AssetDatabase": re.compile(r"^Assets/"),
    "dataPath": re.compile(r"^Assets/"),
}


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise SystemExit(f"{path}: {e}")


@dataclass(frozen=True)
class Fixture:
    full: str
    file: str
    mode: str                                           # EditMode or PlayMode


class Project:
    def __init__(self, root: Path):
        self.root = root.resolve()
        if not (self.root / "Assets").is_dir() or not (self.root / "ProjectSettings").is_dir():
            raise SystemExit(f"{root}: not a Unity project (no Assets and ProjectSettings folders)")
        self.files = self._list()
        self.scripts = {f: csharp.scan(self._text(f)) for f in self.files if f.endswith(".cs")}
        self.startup = {f for f, s in self.scripts.items() if s.startup or s.editor_startup}
        manifest = self.root / "Packages/manifest.json"
        self.testables = bool(manifest.is_file() and _json(manifest).get("testables"))    # tests outside the project
        self.opaque = ""                                # a scene or prefab that is not text
        self.uses = self._edges()
        self.fixtures = self._fixtures()

    def _text(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8-sig", errors="replace")

    def _list(self) -> list[str]:
        out = []
        for top in ("Assets", "Packages"):
            for dirpath, dirs, names in os.walk(self.root / top):
                # Unity ignores these folders too.
                dirs[:] = [d for d in dirs if not d.startswith(".") and not d.endswith("~")]
                here = Path(dirpath).relative_to(self.root).as_posix()
                out += [f"{here}/{n}" for n in names]
        return sorted(out)

    def _edges(self) -> dict[str, set[str]]:
        """file -> the files it can reach in one step."""
        uses: dict[str, set[str]] = defaultdict(set)
        where: dict[str, set[str]] = defaultdict(set)
        for f, s in self.scripts.items():
            for name in s.declares:
                where[name].add(f)
        assets = [a for a in self.files if not a.endswith((".cs", ".meta"))]
        for f, s in self.scripts.items():
            for name in s.mentions & where.keys():
                uses[f] |= where[name]
            for t in s.types:                           # a call on the base may land in the derived class
                for base in t.bases & where.keys():
                    for b in where[base]:
                        uses[b].add(f)
            # Every new project has an editor start-up script (Unity's ReadmeEditor.cs) that looks through all
            # assets for one to show. Taking that at its word would pick every test for every change.
            if s.editor_startup and not s.startup:
                continue
            for word in s.mentions & _LOADERS.keys():
                uses[f].add(f"<{word}>")
            uses[f] |= {f"<{p}>" for p in s.paths}
        # A "<...>" node stands for many files, so that each script using it need not list them all.
        for node in [n for to in uses.values() for n in to if n[0] == "<"]:
            if node not in uses:
                word = node[1:-1]
                match = _LOADERS[word].search if word in _LOADERS else lambda a: a.startswith(word)
                uses[node] = {a for a in assets if match(a)}

        guid: dict[bytes, str] = {}
        for f in self.files:
            if f.endswith(".meta"):
                if m := _GUID.search((self.root / f).read_bytes()):
                    guid[m[1]] = f.removesuffix(".meta")
        for f in self.files:
            if f.endswith(".cs"):
                continue
            path = self.root / f
            with path.open("rb") as h:
                if not f.endswith(_TEXT) and h.read(5) != b"%YAML":
                    if f.endswith((".unity", ".prefab")):
                        self.opaque = f
                    continue
            data = path.read_bytes()
            owner = f.removesuffix(".meta")             # an importer's settings belong to their asset
            uses[owner] |= {guid[g] for g in _GUID.findall(data) if g in guid}
            for name in _CLASS.findall(data):
                uses[owner] |= where.get(re.split("[/+`]", name.decode(errors="replace"))[-1], set())
        # What the project's settings name is loaded whatever the test: the render pipeline, preloaded assets...
        for path in (self.root / "ProjectSettings").glob("*.asset"):
            data = path.read_bytes()
            if path.name == "EditorBuildSettings.asset":            # but not the list of scenes
                data = data.partition(b"m_configObjects")[2]
            self.startup |= {guid[g] for g in _GUID.findall(data) if g in guid}
        for f, to in uses.items():
            to.discard(f)
        return uses

    def _fixtures(self) -> list[Fixture]:
        all_types = [(f, t) for f, s in self.scripts.items() for t in s.types]
        bearing = {t.name for _, t in all_types if t.tests}
        while more := {t.name for _, t in all_types if t.bases & bearing} - bearing:
            bearing |= more                             # tests inherited from a base fixture
        seen = {t.full: Fixture(t.full, f, self._mode(f)) for f, t in all_types if t.name in bearing}
        return sorted(seen.values(), key=lambda x: x.full)

    def _asmdef(self, reference: str) -> dict:
        """The asmdef an .asmref names, by name or as GUID:..."""
        for f in self.files:
            if f.endswith(".asmdef"):
                data, meta = _json(self.root / f), self.root / (f + ".meta")
                guid = _GUID.search(meta.read_bytes()) if meta.is_file() else None
                if reference == data.get("name") or (guid and reference == "GUID:" + guid[1].decode()):
                    return data
        return {}

    def _mode(self, rel: str) -> str:
        for folder in (self.root / rel).parents:
            if folder == self.root:
                break
            for path in [*folder.glob("*.asmdef"), *folder.glob("*.asmref")]:
                data = _json(path)
                if path.suffix == ".asmref":            # these scripts belong to an assembly elsewhere
                    data = self._asmdef(data.get("reference", ""))
                return "EditMode" if data.get("includePlatforms") == ["Editor"] else "PlayMode"
        return "EditMode" if "/Editor/" in rel else "PlayMode"
