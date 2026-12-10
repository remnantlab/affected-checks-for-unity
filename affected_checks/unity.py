"""Find the Unity editor, run tests with it, and judge the result."""
from __future__ import annotations

import os
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .project import Fixture

_FILTER_MAX = 8000                                      # Windows stops a command line at 32767 characters


@dataclass
class Result:
    mode: str                                           # EditMode, PlayMode or compile
    ok: bool
    passed: int = 0
    failed: list[str] = field(default_factory=list)     # "Full.Test.Name: message"
    problem: str = ""                                   # why there is no usable result
    unseen: list[str] = field(default_factory=list)     # picked classes with no test in the result


def find(root: Path, given: str | None) -> str:
    version = re.search(r"m_EditorVersion: (\S+)", (root / "ProjectSettings/ProjectVersion.txt").read_text())
    v = version[1] if version else "?"
    tries = [given] if given else [
        os.environ.get("UNITY_EDITOR"),
        rf"C:\Program Files\Unity\Hub\Editor\{v}\Editor\Unity.exe",
        f"/Applications/Unity/Hub/Editor/{v}/Unity.app/Contents/MacOS/Unity",
        str(Path.home() / f"Unity/Hub/Editor/{v}/Editor/Unity"),
        f"/opt/unity/editors/{v}/Editor/Unity",
    ]
    for t in tries:
        if t and Path(t).is_file():
            return t
    raise SystemExit(f"Unity {v} not found. Give its path with --unity or the UNITY_EDITOR variable.")


def _pattern(fixture: Fixture) -> str:
    return rf"^{re.escape(fixture.full)}(?!\w)"


def covers(fixture: Fixture, test: str) -> bool:
    """Whether the filter for this class takes in this test."""
    return bool(re.match(_pattern(fixture), test))


def test_filter(fixtures: list[Fixture]) -> str:
    """Unity's -testFilter for these classes: patterns on a test's full name, or "" for every test."""
    out = ";".join(_pattern(f) for f in fixtures)
    return "" if len(out) > _FILTER_MAX else out


def _unity(cmd: list[str], log: Path, timeout: int) -> tuple[int | None, str]:
    log.unlink(missing_ok=True)
    try:
        code = subprocess.run([*cmd, "-logFile", str(log)], timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        code = None
    return code, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""


def _problem(code: int | None, log: str, timeout: int) -> str:
    """What the log says went wrong, or "" if it looks fine."""
    if errors := list(dict.fromkeys(re.findall(r"^.*\berror CS\d+: .*$", log, re.M))):
        return "does not compile:\n" + "\n".join(errors[:20])
    if "another Unity instance is running with this project open" in log:
        return "the project is open in another Unity; close it first"
    if code is None:
        return f"no answer after {timeout} s"
    return ""


def run_tests(unity: str, root: Path, mode: str, fixtures: list[Fixture] | None, out: Path, timeout: int,
              extra: list[str], may_be_empty: bool = False) -> Result:
    """Run these classes, or every test of the mode if *fixtures* is None."""
    out.mkdir(parents=True, exist_ok=True)
    xml, log = out / f"{mode}.xml", out / f"{mode}.log"
    xml.unlink(missing_ok=True)                         # an old result must not stand for this run
    cmd = [unity, "-batchmode", "-projectPath", str(root), "-runTests", "-testPlatform", mode,
           "-testResults", str(xml), *extra]
    if fixtures and (pattern := test_filter(fixtures)):
        cmd += ["-testFilter", pattern]
    code, text = _unity(cmd, log, timeout)
    if bad := _problem(code, text, timeout):
        return Result(mode, False, problem=bad)
    try:
        top = ET.parse(xml).getroot()
    except (OSError, ET.ParseError):
        return Result(mode, False, problem=f"Unity left no test result (exit code {code}); see {log}")
    names = [c.get("fullname", "") for c in top.iter("test-case")]
    failed = [f"{c.get('fullname')}: {(c.findtext('failure/message') or '').strip()}"
              for c in top.iter("test-case") if c.get("result") == "Failed"]
    # Unity itself calls a run with these in it a success.
    failed += [f"{s.get('fullname')}: Unity could not load this class"
               for s in top.iter("test-suite") if s.get("type") == "TestFixture" and s.get("runstate") == "NotRunnable"]
    res = Result(mode, code == 0 and not failed, int(top.get("passed", 0)), failed)
    if fixtures:                                        # abstract, or behind an #if, or misread by the scan
        res.unseen = [f.full for f in fixtures if not any(covers(f, n) for n in names)]
    if not int(top.get("total", 0)) and not (may_be_empty and code == 0):
        res.ok, res.problem = False, "no test ran, though some were picked"
    elif not res.ok and not failed:
        res.problem = f"Unity stopped with exit code {code}; see {log}"
    return res


def compile_only(unity: str, root: Path, out: Path, timeout: int, extra: list[str]) -> Result:
    out.mkdir(parents=True, exist_ok=True)
    code, text = _unity([unity, "-batchmode", "-quit", "-projectPath", str(root), *extra], out / "compile.log", timeout)
    bad = _problem(code, text, timeout) or (f"Unity stopped with exit code {code}" if code else "")
    return Result("compile", not bad, problem=bad)
