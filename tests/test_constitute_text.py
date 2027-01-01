"""Checks on the processed Constitute text and its source files."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from src.ingestion.load_constitute import AMENDED_BY_ACT_527, OUTPUT, load_records

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(name="records", scope="module")
def fixture_records():
    """All provisions, parsed from the saved source."""
    return load_records()


@pytest.fixture(name="articles", scope="module")
def fixture_articles(records):
    """Articles by number."""
    return {r["metadata"]["number"]: r for r in records if r["metadata"]["kind"] == "article"}


def test_all_299_articles_once_and_in_order(records):
    """No Article is missing, repeated or out of place."""
    numbers = [r["metadata"]["number"] for r in records if r["metadata"]["kind"] == "article"]
    assert numbers == list(range(1, 300))


def test_every_record_has_text_and_a_unique_id(records):
    """No record is empty and no id is reused."""
    assert len({r["id"] for r in records}) == len(records)
    assert all(r["metadata"]["words"] >= 5 for r in records)


def test_all_26_chapters_present(articles):
    """The Articles span Chapters 1-26."""
    assert {a["metadata"]["chapter_no"] for a in articles.values()} == set(range(1, 27))


def test_act_527_wording_is_present(articles):
    """The text is the 1996 version, and the amended Articles are marked."""
    assert "may hold the citizenship of any other country" in articles[8]["text"]
    assert "within sixty days" in articles[112]["text"]
    assert "Association of Private Broadcasters" in articles[166]["text"]
    assert "not exceeding five years in all" in articles[199]["text"]
    flagged = {n for n, a in articles.items() if a["metadata"]["amended_by"]}
    assert flagged == AMENDED_BY_ACT_527


def test_known_source_errors_are_flagged(articles):
    """Articles where Constitute differs from Act 527 carry a warning."""
    # If Constitute corrects these, the flag should be removed.
    assert "fifteen members" in articles[166]["text"]
    assert "appointed by the President" in articles[211]["text"]
    assert "Ambassador of High Commissioner" in articles[8]["text"]
    flagged = {n for n, a in articles.items() if a["metadata"]["known_issue"]}
    assert flagged == {8, 166, 211}


def test_saved_jsonl_matches_the_source(records):
    """The committed JSONL is what the loader produces today."""
    saved = [json.loads(line) for line in OUTPUT.read_text(encoding="utf-8").splitlines()]
    assert saved == records


def test_source_checksums_match_readme():
    """data/README.md lists the right checksum for every source file."""
    readme = (ROOT / "data" / "README.md").read_text(encoding="utf-8")
    listed = dict(re.findall(r"^\| `source/([^`]+)` \| `([0-9a-f]{64})` \|", readme, re.M))
    on_disk = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (ROOT / "data" / "source").iterdir() if p.name != ".gitkeep"}
    assert listed == on_disk
