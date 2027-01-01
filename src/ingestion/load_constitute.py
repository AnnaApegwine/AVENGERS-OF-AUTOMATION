"""Turn the saved Constitute Project text into one JSON record per provision.

Usage (from the repository root):
    python src/ingestion/load_constitute.py
"""
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "source" / "constitute_ghana_1996.json"
OUTPUT = ROOT / "data" / "processed" / "constitute_1996_articles.jsonl"
DOCUMENT = "Constitution of the Republic of Ghana, 1992 (rev. 1996)"

# Articles changed by the Constitution of the Republic of Ghana (Amendment) Act, 1996.
AMENDED_BY_ACT_527 = {8, 9, 112, 114, 166, 199, 201, 206, 211}

# Places where Constitute's wording differs from Act 527. Each was read on the page images of
# data/source/Constitution Of Ghana.pdf (the OSP scan). The source file is never changed: the
# new wording is applied to the processed text, and the record keeps a note of both wordings.
OVERRIDES = {
    8: {"clause": "8(2)(a)", "authority": "Act 527 (1996), section 1", "pdf_page": 1,
        "old": "Ambassador of High Commissioner",
        "new": "Ambassador or High Commissioner"},
    166: {"clause": "166(1)", "authority": "Act 527 (1996), section 5(b)", "pdf_page": 2,
          "old": "shall consist of fifteen members",
          "new": "shall consist of eighteen members"},
    211: {"clause": "211(a)", "authority": "Act 527 (1996), section 9", "pdf_page": 3,
          "old": "a chairman who shall be appointed by the President acting in consultation "
                 "with the Council of State;",
          "new": "a chairman who shall be the President or his nominee;"},
}


class ConstituteParser(HTMLParser):
    """Collect headings and indented body lines in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []  # ("heading", tag, text) or ("line", depth, label, text)
        self._labels = []  # one entry per open <li>; set to "" once printed
        self._kind = None
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "li":
            match = re.search(r"list-style-type: '([^']*)'", attrs.get("style") or "")
            self._labels.append(match.group(1).strip() if match else "")
        elif tag in ("h2", "h3"):
            self._kind, self._buffer = tag, []
        elif tag == "p":
            # Constitute marks body text with class="content"; a bare <p> is a heading.
            self._kind = "line" if attrs.get("class") == "content" else "p"
            self._buffer = []

    def handle_data(self, data):
        if self._kind:
            self._buffer.append(data)

    def handle_endtag(self, tag):
        if tag == "li":
            self._labels.pop()
        elif tag in ("h2", "h3", "p") and self._kind:
            text = " ".join("".join(self._buffer).split())
            if text and self._kind == "line":
                label = self._labels[-1] if self._labels else ""
                if self._labels:
                    self._labels[-1] = ""
                self.items.append(("line", max(len(self._labels) - 1, 0), label, text))
            elif text:
                self.items.append(("heading", self._kind, text))
            self._kind = None


def read_section(text):
    """Return (kind, chapter number, chapter title) for a top-level heading."""
    chapter = re.match(r"CHAPTER (\d+)\. (.+)", text)
    if chapter:
        return "article", int(chapter[1]), chapter[2]
    kind = {"PREAMBLE": "preamble", "FIRST SCHEDULE": "schedule_section",
            "SECOND SCHEDULE": "oath"}[text.upper().split(".")[0]]
    return kind, None, text


def new_provision(section, number, title):
    """Return an empty provision belonging to the given section."""
    kind, chapter_no, chapter = section
    citation = {"preamble": "Preamble", "article": f"Article {number}",
                "schedule_section": f"First Schedule, section {number}",
                "oath": f"Second Schedule, oath {number}"}[kind]
    return {"kind": kind, "number": number, "title": title, "citation": citation,
            "chapter_no": chapter_no, "chapter": chapter, "lines": [], "clauses": []}


def add_line(provision, depth, label, text):
    """Append one line of body text, noting its number if it is a top-level clause."""
    if depth == 0 and label.isdigit():
        provision["clauses"].append(int(label))
    provision["lines"].append("  " * depth + (f"({label}) " if label else "") + text)


def parse(html):
    """Return a list of provisions: preamble, Articles, schedule sections and oaths."""
    parser = ConstituteParser()
    parser.feed(html)
    provisions, section = [], None
    accepts_text = False  # False between a chapter or part heading and its first provision

    for item in parser.items:
        if item[0] == "line":
            if not accepts_text:
                raise ValueError(f"Text found outside any provision: {item[3][:80]!r}")
            add_line(provisions[-1], *item[1:])
            continue

        _, tag, text = item
        numbered = re.match(r"(\d+)\. (.+)", text)
        accepts_text = True
        if tag == "h2":
            section = read_section(text)
            accepts_text = section[0] == "preamble"
            if accepts_text:
                provisions.append(new_provision(section, None, "Preamble"))
        elif numbered:
            provisions.append(new_provision(section, int(numbered[1]), numbered[2]))
        else:  # a "Part ..." heading
            accepts_text = False
    return provisions


def apply_override(body, override):
    """Replace the old wording, which must appear exactly once, with the new wording."""
    if body.count(override["old"]) != 1:
        raise ValueError(f"Override for {override['clause']} no longer matches the source text")
    return body.replace(override["old"], override["new"])


def to_record(provision, corrected=True):
    """Turn a provision into the id, text and metadata saved to the JSONL file."""
    kind, number = provision["kind"], provision["number"]
    prefix = {"article": "art", "schedule_section": "sched1", "oath": "oath"}.get(kind)
    amended = kind == "article" and number in AMENDED_BY_ACT_527
    override = OVERRIDES.get(number) if kind == "article" and corrected else None
    body = "\n".join(provision["lines"])
    if override:
        body = apply_override(body, override)
    heading = " | ".join([DOCUMENT, provision["chapter"],
                          f"{provision['citation']}: {provision['title']}"])
    return {
        "id": f"{prefix}-{number}" if prefix else "preamble",
        "text": f"{heading}\n\n{body}",
        "metadata": {
            "citation": provision["citation"], "kind": kind, "number": number,
            "title": provision["title"], "chapter_no": provision["chapter_no"],
            "chapter": provision["chapter"], "clauses": provision["clauses"],
            "amended_by": "Act 527 (1996)" if amended else None,
            "words": len(body.split()), "source": "Constitute Project",
            "override": override,
        },
    }


def load_records(source=SOURCE, corrected=True):
    """Read the saved Constitute file and return one record per provision.

    corrected=False gives the wording exactly as Constitute published it.
    """
    html = json.loads(Path(source).read_text(encoding="utf-8"))["html"]
    return [to_record(provision, corrected) for provision in parse(html)]


def main():
    """Check that Articles 1-299 are all present, then write the JSONL file."""
    records = load_records()
    articles = [r["metadata"]["number"] for r in records if r["metadata"]["kind"] == "article"]
    missing = sorted(set(range(1, 300)) - set(articles))
    if missing or len(articles) != 299:
        raise SystemExit(f"Expected Articles 1-299 once each; got {len(articles)}, "
                         f"missing {missing}")
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} records, including all 299 Articles, "
          f"to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
