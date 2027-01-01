"""Checks on the processed Constitute text and its source files."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from src.ingestion.load_constitute import AMENDED_BY_ACT_527, OUTPUT, OVERRIDES, load_records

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


def test_source_errors_are_corrected_and_documented(articles):
    """Articles 8, 166 and 211 carry Act 527's wording, and nothing else was changed."""
    # If Constitute corrects these, load_records() fails and the override should be removed.
    published = {r["id"]: r for r in load_records(corrected=False)}
    assert set(OVERRIDES) == {8, 166, 211}
    for number, article in articles.items():
        before = published[article["id"]]["text"]
        if number in OVERRIDES:
            old, new = OVERRIDES[number]["old"], OVERRIDES[number]["new"]
            assert old in before and old not in article["text"]
            assert article["text"] == before.replace(old, new)
            assert article["metadata"]["override"] == OVERRIDES[number]
        else:
            assert article["text"] == before
            assert article["metadata"]["override"] is None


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
