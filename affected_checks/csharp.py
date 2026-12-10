"""What one C# file declares, mentions and tests. A scan rather than a parse: when unsure it says yes."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_LITERAL = re.compile(
    r'//[^\n]*|/\*.*?\*/'
    r'|\$*"""+.*?"""+'                                  # raw string
    r'|(?:\$@|@\$|@)"(?:[^"]|"")*"'                     # verbatim
    r'|\$?"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])+'", re.S)
_PROSE = re.compile(r"^[ \t]*#[ \t]*(?:region|endregion|error|warning|pragma|line)\b.*", re.M)
_TYPE = r"(?:class|struct|interface|enum|record(?:\s+(?:class|struct))?)"
_TOKEN = re.compile(
    r"\bnamespace\s+(?P<ns>[\w.]+)\s*(?P<nsend>[{;])"
    rf"|\b{_TYPE}\s+@?(?P<type>[^\W\d]\w*)(?P<head>[^{{;#]*)"     # @: Input System writes its classes so
    r"|(?P<test>\[[^\[\]]*\b(?:Test|UnityTest|TestCase|TestCaseSource|Theory|Performance|Combinatorial|Pairwise|Sequential)"
    r"(?:Attribute)?\b)"
    r"|(?P<brace>[{};])")
_DELEGATE = re.compile(r"\bdelegate\s+[^;({]*?([^\W\d]\w*)\s*(?:<[^;({]*>)?\s*\(")
_EXTENSION = re.compile(r"([^\W\d]\w*)\s*(?:<[^;({]*>)?\s*\(\s*(?:\[[^\]]*\]\s*)?this\b")
_WORD = re.compile(r"[^\W\d]\w*")
_PATH = re.compile(r'"(?:\./)?((?:Assets|Packages)\b(?:[/\\][^"{]*)?)')   # up to where an interpolated part begins
_STARTUP = re.compile(r"\[[^\]]*\b(?:RuntimeInitializeOnLoadMethod|SetUpFixture)(?:Attribute)?\b")
_EDITOR_STARTUP = re.compile(r"\[[^\]]*\b(?:InitializeOnLoad|InitializeOnLoadMethod|InitializeOnEnterPlayMode|DidReloadScripts)\b"
                             r"|:[^{};]*\b(?:AssetPostprocessor|ScriptedImporter)\b")


@dataclass
class Type:
    name: str
    full: str                                           # Namespace.Outer+Inner, as NUnit writes it
    bases: set[str]
    tests: bool = False


@dataclass
class Script:
    types: list[Type] = field(default_factory=list)
    declares: set[str] = field(default_factory=set)     # type, delegate and extension method names
    mentions: set[str] = field(default_factory=set)     # every word, strings included (reflection, paths)
    paths: set[str] = field(default_factory=set)        # project paths in its strings, or how they begin
    startup: bool = False                               # runs by itself, whatever the test
    editor_startup: bool = False                        # the same, in the editor: on opening, on an import
    global_using: bool = False


def _without(text: str, strings: bool) -> str:
    """The text without its comments, and without its strings too if *strings*."""
    def sub(m: re.Match) -> str:
        comment = m[0].startswith(("//", "/*"))
        return " " if comment else '""' if strings else m[0]
    return _LITERAL.sub(sub, _PROSE.sub("", text))


def scan(text: str) -> Script:
    code = _without(text, strings=True)
    said = _without(text, strings=False)
    out = Script(mentions=set(_WORD.findall(said)), paths={re.sub(r"\\+", "/", p) for p in _PATH.findall(said)})
    out.startup = bool(_STARTUP.search(code))
    out.editor_startup = bool(_EDITOR_STARTUP.search(code))
    out.global_using = bool(re.search(r"\bglobal\s+using\b", code))
    out.declares |= set(_DELEGATE.findall(code)) | set(_EXTENSION.findall(code))

    ns: list[str] = []                                  # a file-scoped namespace never closes
    stack: list[tuple[str, object]] = []                # one entry per open brace
    pending: Type | None = None
    for m in _TOKEN.finditer(code):
        if m["ns"]:
            ns.append(m["ns"])
            if m["nsend"] == "{":
                stack.append(("ns", None))
        elif m["type"] and m["type"] not in ("where", "class", "struct", "new"):
            outer = next((t for k, t in reversed(stack) if k == "type"), None)
            full = f"{outer.full}+{m['type']}" if outer else ".".join([*ns, m["type"]])
            head = m["head"]
            bases = set(_WORD.findall(head.split(":", 1)[1].split(" where ")[0])) if ":" in head else set()
            pending = Type(m["type"], full, bases)
            out.types.append(pending)
            out.declares.add(pending.name)
        elif m["test"]:
            owner = next((t for k, t in reversed(stack) if k == "type"), None)
            if owner:
                owner.tests = True
        elif m["brace"] == "{":
            stack.append(("type", pending) if pending else ("", None))
            pending = None
        elif m["brace"] == "}":
            if stack and stack.pop()[0] == "ns":
                ns.pop()
        elif m["brace"] == ";":
            pending = None
    return out
