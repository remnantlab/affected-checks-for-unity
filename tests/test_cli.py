import pytest

from affected_checks import cli, unity
from affected_checks.project import Fixture
from affected_checks.select import Picked

CAM, DOOR = Fixture("G.Cam", "a.cs", "EditMode"), Fixture("G.CamDoor", "b.cs", "EditMode")


@pytest.mark.parametrize("failed, said", [
    ([], "no test failed"),
    (["G.Cam.A: want 1"], "every failed test was picked"),
    (["G.Cam.A: want 1", "G.CamDoor.B: want 2"], "1 of 2 failed tests not picked"),
])
def test_compare(tmp_path, monkeypatch, capsys, failed, said):
    for d in ("Assets", "ProjectSettings"):
        (tmp_path / d).mkdir()
    ran = []
    monkeypatch.setattr(cli.Project, "_fixtures", lambda self: [CAM, DOOR])
    monkeypatch.setattr(cli, "changes", lambda *a: [])
    monkeypatch.setattr(cli, "pick", lambda *a: Picked([CAM]))
    monkeypatch.setattr(unity, "find", lambda *a: "unity")
    monkeypatch.setattr(unity, "run_tests", lambda editor, root, mode, fixtures, *a, **k:
                        ran.append(fixtures) or unity.Result(mode, not failed, 2, failed))
    code = cli.main(["run", "--compare", "--project", str(tmp_path)])
    out = capsys.readouterr().out
    assert ran == [None] and code == bool(failed)               # every test, whatever was picked
    assert said in out
    assert ("G.CamDoor.B" in out.split("compare:")[1]) == (len(failed) == 2)
