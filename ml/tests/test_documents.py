"""What the documents promise can be done: their links lead somewhere, and their example runs."""

import re
import subprocess

import cv2
import numpy as np
import pytest

from farwall import served

ROOT = served.CONTRACT.parent
OWNERS = {"AUTHORITY.md", "BUILD-WORKFLOW.md", "DESIGN-WORKFLOW.md", "WORKFLOW.md"}  # The owner's rules for every project. They are not part of this one.
KNOWN = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"], cwd=ROOT,
                       capture_output=True, text=True).stdout.split()


@pytest.mark.parametrize("name", KNOWN)
def test_every_link_leads_somewhere(name):
    text = re.sub(r"```.*?```", "", (ROOT / name).read_text(encoding="utf8"), flags=re.DOTALL)
    links = [link for link in re.findall(r"\]\(([^)\s]+)\)", text) if not re.match(r"https?:|#", link)]
    gone = [link for link in links if not ((ROOT / name).parent / link.partition("#")[0]).exists()]
    assert not gone


@pytest.mark.parametrize("name", KNOWN)
def test_every_named_document_exists(name):
    """Documents name each other in backticks, from their own folder or from the project folder."""
    named = set(re.findall(r"`([\w./-]+\.md)`", (ROOT / name).read_text(encoding="utf8"))) - OWNERS
    places = [(ROOT / name).parent, ROOT, ROOT / "docs"]
    gone = sorted(other for other in named if not any((place / other).exists() for place in places))
    assert not gone


def test_the_example_in_the_model_card_runs(tmp_path, monkeypatch, capsys):
    photo = cv2.imread(str(ROOT / "web/public/examples/loft.webp"))
    assert photo is not None
    cv2.imwrite(str(tmp_path / "room.jpg"), photo)
    monkeypatch.chdir(tmp_path)
    [code] = re.findall(r"```python\n(.*?)```", (ROOT / "docs/model-card.md").read_text(encoding="utf8"), re.DOTALL)
    exec(compile(code, "docs/model-card.md", "exec"), {})
    said = capsys.readouterr().out
    lens = float(re.search(r"lens (\d+) mm", said)[1])
    assert np.log(lens / 13) == pytest.approx(0, abs=0.4) and "a room: True" in said
