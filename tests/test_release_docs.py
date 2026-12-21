"""What v1.0 promises in its documents and workflows: the demo link and the data sentence, backups, Node 24 actions."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
DEMO = "https://mae2014.github.io/cio-portfolio-briefing-agent/"
# Each action at the first major version that runs on Node 24 (read in its action.yml; upload-pages-artifact v5 is a
# composite that calls upload-artifact v7).
NODE24 = {"actions/checkout": 5, "actions/setup-python": 6, "actions/upload-artifact": 6,
          "actions/upload-pages-artifact": 5, "actions/deploy-pages": 5,
          "github/codeql-action/init": 4, "github/codeql-action/analyze": 4}


def test_the_readme_opens_with_the_demo_and_the_data_sentence_in_both_languages():
    head = README[:1500]
    assert DEMO in head
    assert "Systelia receives, stores and sees none of your data." in head
    assert "Systelia ne reçoit, ne stocke et ne voit aucune de vos données." in head


def test_the_readme_explains_how_to_back_up_reviews():
    section = README.split("## Back up your reviews", 1)[1].split("\n## ", 1)[0]
    assert "Sauvegarder vos revues" in section
    for words in ("cio-control backup", "cio-control restore", "--force", "cio-control verify", "MANIFEST.json"):
        assert words in section, words
    assert "docs/INSTALL.md" in README


def test_every_github_action_runs_on_node_24():
    seen = {}
    for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
        text = workflow.read_text(encoding="utf-8")
        tags = dict(re.findall(r"uses:\s*(\S+)\s+#\s*(v\d+)", text))   # a commit-SHA pin carries its tag as a comment (D1)
        for job in yaml.safe_load(text)["jobs"].values():
            for step in job["steps"]:
                if "uses" in step:
                    name, version = step["uses"].split("@")
                    seen[name] = int(re.fullmatch(r"v(\d+)", tags.get(step["uses"], version)).group(1))
    assert set(seen) <= set(NODE24) and seen, seen
    assert all(seen[n] >= NODE24[n] for n in seen), seen
