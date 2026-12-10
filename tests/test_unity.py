import sys

import pytest

from affected_checks import unity
from affected_checks.project import Fixture

FX = [Fixture("G.CamTests", "a.cs", "EditMode")]
GOOD = '<test-run total="1" passed="1"><test-case fullname="G.CamTests.A" result="Passed"/></test-run>'
BAD = ('<test-run total="1" passed="0"><test-case fullname="G.CamTests.A" result="Failed">'
       "<failure><message>want 1</message></failure></test-case></test-run>")


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """Stands in for Unity: writes the log and the results it is told to."""
    def make(code=0, xml="", log="", sleep=0):
        script = tmp_path / "fake.py"
        script.write_text(f"""
import sys, time
a = sys.argv
open(a[a.index('-logFile') + 1], 'w').write({log!r})
if {xml!r} and '-testResults' in a: open(a[a.index('-testResults') + 1], 'w').write({xml!r})
time.sleep({sleep})
sys.exit({code})
""")
        real = unity.subprocess.run
        monkeypatch.setattr(unity.subprocess, "run", lambda cmd, **k: real([sys.executable, str(script), *cmd[1:]], **k))
        return unity.run_tests("unity", tmp_path, "EditMode", FX, tmp_path / "out", 5, [])
    return make


def test_a_passing_run(fake):
    r = fake(xml=GOOD)
    assert r.ok and r.passed == 1


def test_a_picked_class_that_did_not_run_is_named(fake):
    assert fake(xml=GOOD.replace("CamTests", "Other")).unseen == ["G.CamTests"]


def test_a_failing_test(fake):
    r = fake(2, BAD)
    assert not r.ok and r.failed == ["G.CamTests.A: want 1"]


@pytest.mark.parametrize("kw, says", [
    (dict(code=1, log="Assets/A.cs(1,1): error CS0103: no such name"), "CS0103"),
    (dict(code=0, log="Assets/A.cs(1,1): error CS0103: no such name", xml=GOOD), "CS0103"),
    (dict(code=0), "no test result"),
    (dict(code=0, xml='<test-run total="0" passed="0"/>'), "no test ran"),
    (dict(code=3, xml=GOOD), "exit code 3"),
    (dict(code=1, log="It looks like another Unity instance is running with this project open."), "another Unity"),
])
def test_a_run_that_only_looks_fine_fails(fake, kw, says):
    r = fake(**kw)
    assert not r.ok and says in r.problem


def test_an_old_result_does_not_count(fake):
    assert fake(xml=GOOD).ok
    assert not fake(code=0).ok


def test_the_filter_names_whole_classes():
    import re
    p = unity.test_filter(FX)
    assert re.search(p, "G.CamTests.A") and re.search(p, "G.CamTests+Inner.A") and not re.search(p, "G.CamTestsMore.A")
    assert unity.test_filter(FX * 2000) == ""


def test_an_empty_run_is_fine_only_where_it_may_be(tmp_path, fake):
    empty = '<test-run total="0" passed="0"/>'
    assert not fake(xml=empty).ok
    assert unity.run_tests("unity", tmp_path, "EditMode", None, tmp_path / "out", 5, [], may_be_empty=True).ok


def test_a_class_is_unseen_though_another_begins_with_its_name(tmp_path, fake):
    r = fake(xml=GOOD.replace("G.CamTests.A", "G.CamTestsMore.A"))
    assert r.unseen == ["G.CamTests"]


def test_a_class_unity_could_not_load_fails(fake):
    r = fake(xml=GOOD.replace("<test-case", '<test-suite type="TestFixture" fullname="G.Odd" runstate="NotRunnable">'
                              "</test-suite><test-case"))
    assert not r.ok and r.failed == ["G.Odd: Unity could not load this class"]
