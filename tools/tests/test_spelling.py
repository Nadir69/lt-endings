import shutil
import subprocess
from pathlib import Path

import pytest
import spelling
from spelling import check_spelling

DICT = str(Path(__file__).parents[2] / ".cache" / "hunspell" / "myspell-lt-1.3.2" / "lt_LT")


def test_check_spelling_uses_runner(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, 0, stdout="naktio\n", stderr="")

    monkeypatch.setattr(spelling.shutil, "which", lambda name: "/usr/bin/hunspell")
    monkeypatch.setattr(spelling.subprocess, "run", fake_run)
    assert check_spelling(["naktis", "naktio"], "dict/base") == {"naktio"}
    cmd, kwargs = calls[0]
    assert cmd == ["hunspell", "-d", "dict/base", "-l", "-i", "UTF-8"]
    assert kwargs["input"] == "naktis\nnaktio\n"


def test_check_spelling_without_hunspell(monkeypatch):
    monkeypatch.setattr(spelling.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="brew install hunspell"):
        check_spelling(["naktis"], "x")


def test_check_spelling_empty():
    assert check_spelling([], "x") == set()


@pytest.mark.skipif(shutil.which("hunspell") is None or not Path(DICT + ".dic").exists(),
                    reason="hunspell or dictionary not installed")
def test_check_spelling_real():
    assert check_spelling(["naktis", "nakčiai", "naktio"], DICT) == {"naktio"}
