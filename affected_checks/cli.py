from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import unity
from .project import Project
from .select import Picked, changes, pick


def _show(picked: Picked, total: int) -> None:
    print(f"{len(picked.changed)} changed, {len(picked.fixtures)} of {total} test classes picked")
    if picked.everything:
        print(f"  all: {picked.everything}")
    for full, path in picked.why.items():
        print(f"  {full}: {' <- '.join(path)}")


def _run(args, project: Project, picked: Picked) -> int:
    root = project.root
    results = []
    everything = picked.everything or args.compare
    fixtures = project.fixtures if args.compare else picked.fixtures
    for mode in ("EditMode", "PlayMode"):
        chosen = [f for f in fixtures if f.mode == mode]
        if chosen or (everything and project.testables):
            editor = unity.find(root, args.unity)
            print(f"{mode}: running", flush=True)
            results.append(unity.run_tests(editor, root, mode, None if everything else chosen,
                                           Path(args.out).resolve(), args.timeout, args.extra, not chosen))
    if not results and (picked.everything or any(c.path.endswith(".cs") for c in picked.changed)):
        print("no test to run; compiling", flush=True)
        results.append(unity.compile_only(unity.find(root, args.unity), root, Path(args.out).resolve(),
                                          args.timeout, args.extra))
    for r in results:
        print(f"{r.mode}: {'ok' if r.ok else 'FAILED'}" + ("" if r.mode == "compile" else f", {r.passed} passed"))
        for line in [*r.failed, *([r.problem] if r.problem else [])]:
            print("  " + line.replace("\n", "\n  "))
        if r.unseen:
            print(f"  note: no test ran in {', '.join(r.unseen)}")
    if args.compare:
        _compare(picked, [line for r in results for line in r.failed])
    return 0 if all(r.ok for r in results) else 1


def _compare(picked: Picked, failed: list[str]) -> None:
    """Say which failed tests a run without --compare would have skipped."""
    missed = [] if picked.everything else [f for f in failed if not any(unity.covers(x, f) for x in picked.fixtures)]
    if missed:
        print(f"compare: {len(missed)} of {len(failed)} failed tests not picked: missed, or broken before the change")
        for line in missed:
            print("  " + line.split(": ")[0])
    else:
        print("compare: every failed test was picked" if failed else
              "compare: no test failed, so this says nothing about what is missed")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):             # a Windows console may not be UTF-8
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(prog="affected-checks", description="Run only the Unity tests a change can reach.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("list", "show the picked test classes and why"), ("run", "run them")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--project", default=".", help="the Unity project (default: this folder)")
        p.add_argument("--since", default="HEAD", help="branch or commit to compare with (default: uncommitted work)")
        p.add_argument("--all", action="store_true", help="pick every test")
        if name == "list":
            p.add_argument("--json", action="store_true")
        else:
            p.add_argument("--compare", action="store_true",
                           help="run every test, then list the failed ones that would have been skipped")
            p.add_argument("--unity", help="path of the Unity editor (default: UNITY_EDITOR, then Unity Hub's folder)")
            p.add_argument("--out", default="affected-checks-results", help="where the results and logs go")
            p.add_argument("--timeout", type=int, default=3600, help="seconds for one Unity run")
            p.add_argument("extra", nargs="*", help="more arguments for Unity, after --")
    args = ap.parse_args(argv)
    root = Path(args.project).resolve()
    project = Project(root)
    if args.all:
        picked = Picked(project.fixtures, everything="--all")
    else:
        picked = pick(project, changes(root, args.since))

    if args.cmd == "run":
        _show(picked, len(project.fixtures))
        return _run(args, project, picked)
    if args.json:
        modes = {m: [f.full for f in picked.fixtures if f.mode == m] for m in ("EditMode", "PlayMode")}
        print(json.dumps({"changed": [c.path for c in picked.changed], "everything": picked.everything or None,
                          "tests": modes, "why": picked.why,
                          # null: run nothing. "": run every test of the mode.
                          "filter": {m: None if not modes[m] else "" if picked.everything else
                                     unity.test_filter([f for f in picked.fixtures if f.mode == m]) for m in modes}},
                         ensure_ascii=False, indent=2))
    else:
        _show(picked, len(project.fixtures))
    return 0


if __name__ == "__main__":
    sys.exit(main())
