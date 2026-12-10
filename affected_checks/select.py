"""Which files changed, and which tests that can reach."""
from __future__ import annotations

import re
import subprocess
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from .project import Fixture, Project

# Nothing in the files says who depends on these.
_EVERYTHING = re.compile(r"^(ProjectSettings/|Packages/[^/]+$)|\.(asmdef|asmref|rsp|dll)(\.meta)?$")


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
    parts = _git(root, "diff", "--name-status", "--no-renames", "--relative", "-z", base).split("\0")
    out = [Change(p, s == "D") for s, p in zip(parts[::2], parts[1::2])]
    out += [Change(p) for p in _git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]
    return [c for c in out if c.path.startswith(("Assets/", "Packages/", "ProjectSettings/"))]


def pick(project: Project, changed: list[Change]) -> Picked:
    out = Picked([], changed=changed)
    for c in changed:
        script = project.scripts.get(c.path)
        if _EVERYTHING.search(c.path):
            out.everything = f"{c.path} changed, and any test may depend on it"
        elif c.deleted:
            # shortcut: what pointed at a deleted file is gone from the tree; read it from git if this runs too much
            out.everything = f"{c.path} was deleted"
        elif script and script.global_using:
            out.everything = f"{c.path} has a global using"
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
            out.everything = f"{f} runs on its own at start-up and reaches the change"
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
                path.append(f)
                f = came[f]
            out.why[fx.full] = path
    return out
