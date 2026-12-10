"""Which files changed, and which tests that can reach."""
from __future__ import annotations

import re
import subprocess
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from .project import Fixture, Project

# Nothing in the files says who depends on these.
_EVERYTHING = re.compile(r"^(ProjectSettings/|Packages/[^/]+$)|\.(asmdef|asmref|rsp|dll|so|dylib|a|jslib)(\.meta)?$|\.bundle(/|\.meta$)")


@dataclass
class Change:
    path: str
    deleted: bool = False


@dataclass
class Picked:
    fixtures: list[Fixture]
    why: dict[str, list[str]] = field(default_factory=dict)     # fixture -> the files from it to the change
    everything: str = ""                                        # why all of them, if it is all of them
    changed: list[Change] = field(default_factory=list)


def _git(root: Path, *args: str) -> str:
    p = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if p.returncode:
        raise SystemExit(f"git {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout.decode("utf-8", "surrogateescape")


def changes(root: Path, since: str) -> list[Change]:
    """Everything that differs from where HEAD left *since*, the uncommitted work included."""
    base = _git(root, "merge-base", since, "HEAD").strip()
    # -z: without it git quotes a name that is not ASCII. --no-renames: a move lists the old path too.
    manifest = root / "Packages/manifest.json"
    # A "file:" package may lie outside the project, so there a change anywhere in the repository counts.
    local = manifest.is_file() and '"file:' in manifest.read_text(encoding="utf-8-sig")
    top = root / _git(root, "rev-parse", "--show-cdup").strip() if local else root
    prefix = _git(root, "rev-parse", "--show-prefix").strip() if local else ""
    parts = _git(top, "diff", "--name-status", "--no-renames", "--relative", "-z", base).split("\0")
    out = [Change(p, s == "D") for s, p in zip(parts[::2], parts[1::2])]
    out += [Change(p) for p in _git(top, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]
    inside = tuple(prefix + d for d in ("Assets/", "Packages/", "ProjectSettings/"))
    return [Change(c.path.removeprefix(prefix), c.deleted) if c.path.startswith(inside) else Change("../" + c.path, c.deleted)
            for c in out if local or c.path.startswith(inside)]


def pick(project: Project, changed: list[Change]) -> Picked:
    out = Picked([], changed=changed)
    if changed and project.opaque:
        out.everything = f"{project.opaque} is not text (binary serialization, or Git LFS not pulled?)"
        changed = []
    files = {f.removesuffix(".meta") for f in project.files}
    for c in changed:
        script = project.scripts.get(c.path)
        if _EVERYTHING.search(c.path):
            out.everything = f"{c.path} changed, and any test may depend on it"
        elif c.path.startswith("../"):
            if re.search(r"\.(cs|unity|prefab|asset|asmdef|json)(\.meta)?$", c.path):
                out.everything = f"{c.path[3:]} changed, and the project uses a package outside itself"
        elif c.deleted:
            # shortcut: what pointed at a deleted file is gone from the tree; read it from git if this runs too much
            out.everything = f"{c.path} was deleted"
        elif script and script.global_using:
            out.everything = f"{c.path} has a global using"
        elif c.path.removesuffix(".meta") not in files and not re.search(r"(^|/)\.|~/", c.path):
            out.everything = f"{c.path} is not a file Unity reads here (a submodule?)"
        if out.everything:
            break

    used_by: dict[str, set[str]] = defaultdict(set)
    for f, to in project.uses.items():
        for t in to:
            used_by[t].add(f)
    came: dict[str, str | None] = {c.path.removesuffix(".meta"): None for c in changed}
    queue = deque(came)
    while queue:
        f = queue.popleft()
        if f in project.startup and not out.everything:
            out.everything = f"{f} is loaded whatever the test and reaches the change"
        for user in sorted(used_by[f]):
            if user not in came:
                came[user] = f
                queue.append(user)

    if out.everything:
        out.fixtures = project.fixtures
        return out
    for fx in project.fixtures:
        if fx.file in came:
            out.fixtures.append(fx)
            path, f = [], fx.file
            while f is not None:
                if f[0] != "<":                         # Project's stand-in for many files
                    path.append(f)
                f = came[f]
            out.why[fx.full] = path
    return out
