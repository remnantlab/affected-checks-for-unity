import subprocess

import pytest

from affected_checks.csharp import scan
from affected_checks.project import Project
from affected_checks.select import Change, changes, pick

NUNIT = "using NUnit.Framework;\n"
FILES = {
    "ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.3.30f1\n",
    "Packages/manifest.json": "{}",
    "Assets/Code/Table.cs": "class Table { string p = Application.streamingAssetsPath; }",
    "Assets/Code/Camera.cs": "public class Cam { }  // Table is only a word in a comment",
    "Assets/Code/Enemy.cs": "public abstract class Enemy { public abstract int Hit(); }",
    "Assets/Code/Wolf.cs": "public class Wolf : Enemy { public override int Hit() => 3; }",
    "Assets/Code/Ext.cs": "static class Ext { public static int Twice(this int x) => x * 2; }",
    "Assets/Code/Door.cs": "public class Door : MonoBehaviour { }",
    "Assets/Code/Door.cs.meta": "guid: " + "d" * 32,
    "Assets/Scenes/Town.unity": "%YAML 1.1\n m_Script: {fileID: 1, guid: " + "d" * 32 + "}",
    "Assets/StreamingAssets/몬스터.json": "{}",
    "Assets/Art/rock.png": "png",
    "Assets/Data/items.txt": "sword",
    "Assets/Data/spare.txt": "shield",
    "Assets/UI/Menu.uxml": '<Style src="project://database/Assets/UI/Menu.uss?fileID=1&amp;guid=' + "e" * 32 + '"/>',
    "Assets/UI/Menu.uxml.meta": "guid: " + "f" * 32,
    "Assets/UI/Menu.uss": "Button { }",
    "Assets/UI/Menu.uss.meta": "guid: " + "e" * 32,
    "Assets/UI/Menu.prefab": "%YAML 1.1\n sourceAsset: {fileID: 1, guid: " + "f" * 32 + "}",
    "Assets/Tests/ItemTests.cs": NUNIT + 'class ItemTests { [Test] public void A() { File.ReadAllText("Assets/Data/items.txt"); } }',
    "Assets/Tests/MenuTests.cs": NUNIT + 'class MenuTests { [Test] public void A() { Load($"Assets/UI/{x}.prefab"); } }',
    "Assets/Tests/T.asmdef": '{"name": "T", "includePlatforms": ["Editor"]}',
    "Assets/Tests/TableTests.cs": NUNIT + "namespace G { class TableTests { [Test] public void A() { new Table(); } } }",
    "Assets/Tests/CamTests.cs": NUNIT + "namespace G;\nclass CamTests { [Test] public void A() { new Cam(); } }",
    "Assets/Tests/EnemyTests.cs": NUNIT + "class EnemyTests { [Test] public void A(Enemy e) { e.Hit(); } }",
    "Assets/Tests/ExtTests.cs": NUNIT + "class ExtTests { [TestCase(1)] public void A(int x) { x.Twice(); } }",
    "Assets/Play/P.asmdef": '{"name": "P", "includePlatforms": []}',
    "Assets/Play/TownTests.cs": NUNIT + 'class TownTests { [UnityTest] public IEnumerator A() { SceneManager.LoadScene("Town"); yield return null; } }',
}


@pytest.fixture
def root(tmp_path):
    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True,
                       capture_output=True)
    for name, text in FILES.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "start")
    return tmp_path


def after(root, *paths):
    for p in paths:
        with (root / p).open("a", encoding="utf-8") as f:
            f.write("\n ")
    return pick(Project(root), changes(root, "HEAD"))


@pytest.mark.parametrize("path, want", [
    ("Assets/Code/Table.cs", ["G.TableTests"]),
    ("Assets/Code/Camera.cs", ["G.CamTests"]),
    ("Assets/Code/Wolf.cs", ["EnemyTests"]),                    # the test names only the base class
    ("Assets/Code/Ext.cs", ["ExtTests"]),                       # an extension method names no class
    ("Assets/Code/Door.cs", ["TownTests"]),                     # through the scene it stands in
    ("Assets/Data/items.txt", ["ItemTests"]),                   # a test names it by its path
    ("Assets/Data/spare.txt", []),
    ("Assets/UI/Menu.uss", ["MenuTests"]),                      # prefab -> UXML -> USS, and a path made at run time
    ("Assets/Code/Door.cs.meta", ["TownTests"]),
    ("Assets/Scenes/Town.unity", ["TownTests"]),
    ("Assets/StreamingAssets/몬스터.json", ["G.TableTests"]),    # data, and a name that is not ASCII
    ("Assets/Tests/CamTests.cs", ["G.CamTests"]),
    ("Assets/Art/rock.png", []),
])
def test_a_change_picks_what_reaches_it(root, path, want):
    got = after(root, path)
    assert ([f.full for f in got.fixtures], got.everything) == (want, "")


@pytest.mark.parametrize("path", ["Packages/manifest.json", "ProjectSettings/ProjectVersion.txt", "Assets/Tests/T.asmdef"])
def test_a_file_anything_may_depend_on_picks_all(root, path):
    got = after(root, path)
    assert path in got.everything and len(got.fixtures) == 7


def test_a_deleted_file_picks_all(root):
    (root / "Assets/Code/Table.cs").unlink()
    got = pick(Project(root), changes(root, "HEAD"))
    assert "deleted" in got.everything and len(got.fixtures) == 7


def test_startup_code_that_reaches_the_change_picks_all(root):
    (root / "Assets/Code/Boot.cs").write_text("class Boot { [RuntimeInitializeOnLoadMethod] static void Go() => new Cam(); }")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "boot"], cwd=root, check=True)
    assert "Boot.cs" in after(root, "Assets/Code/Camera.cs").everything


def test_the_readme_script_of_a_new_project_does_not_pick_all(root):
    (root / "Assets/Readme.cs").write_text(
        "[InitializeOnLoad] class ReadmeEditor { void F() => AssetDatabase.FindAssets(\"Readme\"); }")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "readme"], cwd=root, check=True)
    got = after(root, "Assets/Code/Door.cs")
    assert ([f.full for f in got.fixtures], got.everything) == (["TownTests"], "")


def test_nothing_changed_picks_nothing(root):
    got = pick(Project(root), changes(root, "HEAD"))
    assert not got.fixtures and not got.everything


def test_a_project_below_the_repository_root(root):
    game = root / "sub"
    game.mkdir()
    for d in ("Assets", "Packages", "ProjectSettings"):
        (root / d).rename(game / d)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "move"], cwd=root, check=True)
    assert [f.full for f in after(game, "Assets/Code/Camera.cs").fixtures] == ["G.CamTests"]


def commit(root):
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "more"], cwd=root, check=True)


def test_a_package_outside_the_project_picks_all(root):
    game = root / "game"
    game.mkdir()
    for d in ("Assets", "Packages", "ProjectSettings"):
        (root / d).rename(game / d)
    (game / "Packages/manifest.json").write_text('{"dependencies": {"a.b": "file:../../shared"}}')
    (root / "shared").mkdir()
    (root / "shared/A.cs").write_text("class A {}")
    commit(root)
    assert [f.full for f in after(game, "Assets/Code/Camera.cs").fixtures] == ["G.CamTests"]
    (root / "README.md").write_text("words")
    assert not pick(Project(game), changes(game, "HEAD")).everything
    (root / "shared/A.cs").write_text("class A { int x; }")
    assert "shared/A.cs" in pick(Project(game), changes(game, "HEAD")).everything


def test_a_submodule_picks_all(root):
    assert "submodule" in pick(Project(root), [Change("Assets/Lib")]).everything


def test_an_asmref_takes_the_mode_of_its_assembly(root):
    (root / "Assets/Play/P.asmdef").unlink()
    (root / "Assets/Play/P.asmref").write_text('{"reference": "T"}')
    assert {f.full: f.mode for f in Project(root).fixtures}["TownTests"] == "EditMode"


def test_an_unknown_base_is_an_error(root):
    with pytest.raises(SystemExit, match="nowhere"):
        changes(root, "nowhere")


def test_modes_and_why(root):
    assert {f.full: f.mode for f in Project(root).fixtures}["TownTests"] == "PlayMode"
    assert after(root, "Assets/Code/Door.cs").why["TownTests"] == [
        "Assets/Play/TownTests.cs", "Assets/Scenes/Town.unity", "Assets/Code/Door.cs"]


def test_scan_names_types_as_nunit_does():
    s = scan(NUNIT + '''
namespace A.B {
    // class Commented { [Test]
    class Outer<T> where T : class {
        string brace = "}} class InString {", at = @"c:\\";
        char c = '}';
        class Inner : Base, IThing<int> { [Test, Category("x")] public void M() { if (true) { } } }
    }
    record Row(int X);
    enum Kind { One }
}''')
    assert [t.full for t in s.types] == ["A.B.Outer", "A.B.Outer+Inner", "A.B.Row", "A.B.Kind"]
    inner = s.types[1]
    assert inner.tests and not s.types[0].tests and {"Base", "IThing"} <= inner.bases


def test_tests_inherited_from_a_base_fixture(root):
    (root / "Assets/Tests/Base.cs").write_text(NUNIT + "abstract class BaseT { [Test] public void A() {} }")
    (root / "Assets/Tests/Child.cs").write_text("class ChildT : BaseT { }")
    assert {"ChildT", "BaseT"} <= {f.full for f in Project(root).fixtures}


def test_the_reason_lists_only_files(root):
    got = after(root, "Assets/Data/items.txt")
    assert got.why == {"ItemTests": ["Assets/Tests/ItemTests.cs", "Assets/Data/items.txt"]}


@pytest.mark.parametrize("path, text", [
    ("Assets/Plugins/x86_64/libthing.so", "old"),
    ("Assets/Editor/Scale.cs", "class Scale : UnityEditor.AssetPostprocessor { }"),
    ("Assets/Settings/Pipeline.asset", "%YAML 1.1\n"),          # named by GraphicsSettings below
    ("Assets/Scenes/Binary.unity", "\0\0"),
])
def test_what_no_file_points_to_picks_all(root, path, text):
    new = {path: text, "Assets/Settings/Pipeline.asset.meta": "guid: " + "a" * 32,
           "ProjectSettings/GraphicsSettings.asset": "%YAML 1.1\n m_Pipeline: {fileID: 1, guid: " + "a" * 32 + "}"}
    for name, body in new.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], cwd=root, check=True)
    assert path in after(root, path).everything


def test_a_class_an_asset_holds_by_name(root):
    (root / "Assets/Scenes/Town.unity").write_text(
        "%YAML 1.1\n type: {class: Cam, ns: , asm: Assembly-CSharp}", encoding="utf-8")
    got = pick(Project(root), [Change("Assets/Code/Camera.cs")])
    assert [f.full for f in got.fixtures] == ["G.CamTests", "TownTests"]


def test_attributes_by_their_full_names():
    assert scan("class A { [NUnit.Framework.TestAttribute] void B() { } }").types[0].tests
    assert scan("class A { [Combinatorial] void B([Values] bool b) { } }").types[0].tests


def test_class_names_that_are_hard_to_read():
    assert scan("public partial class @Controls : IInputActions { }").declares == {"Controls"}      # Input System's own
    assert scan("#if A\nclass X\n#else\nclass Y : Z\n#endif\n{ }").declares == {"X", "Y"}
    assert scan("#region my struct\npublic class V { }\n#endregion").declares == {"V"}
