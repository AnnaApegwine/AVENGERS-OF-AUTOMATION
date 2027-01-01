"""List word differences between the Constitute text and the WIPO Lex copy (GH014).

The WIPO copy is scanned: Act 527 comes first, then the 1992 text. Many of the
differences printed here are scanning errors, so each one needs a human reading.
See evaluation/results/wipo_comparison.md for the reviewed outcome.

Usage: python evaluation/compare_wipo.py
"""
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIPO = ROOT / "data" / "source" / "wipo_gh014_page_text.txt"
ARTICLES = ROOT / "data" / "processed" / "constitute_1996_articles.jsonl"

# Article: list of (start, end) patterns marking its passages in the WIPO text.
ACT_8 = (r"8 \(I\) A citizen of Ghana may hold", r"Article 9 of the Constitution amended")
ACT_114 = (r"114\. A person who has served", r"Article 166 of the Constitution amended")
ACT_166 = (r"Article 166 of the Constitution amended", r"Article 199 of the Constitution amended")
ACT_206 = (r"Article 206 of the Constitution amended", r"Article 211 of the Constitution amended")
PASSAGES = {
    3: [(r"DEFENCE OF THE CONSTITUTION 3\.", r"\n3\nCHAPTER TWO")],
    8: [ACT_8],
    12: [(r"HUMAN RIGHTS AND FREEDOMS 12\.", r"PROTECTION OF ?RIGHT TO ?LIFE 13")],
    14: [(r"PROTECTION OF PERSONAL LIBERTY 14\.", r"RESPECT ?FOR HUMAN DIGNITY 15")],
    42: [(r"42\. Every citizen of Ghana", r"ELECTORAL COMMISSION 43")],
    66: [(r"TERM OF OFFICE OF PRESIDENT!", r"PRESIDENTIAL MESSAGES 67")],
    114: [ACT_114],
    166: [(r"NATIONAL MEDIA COMMISSION 1 66", r"FUNCTIONS OF THE COMMISSION 1 67"), ACT_166],
    206: [(r"206\. There shall be established", r"FUNCTIONS OF PRISONS SERVICE COUNCIL"), ACT_206],
    290: [(r"ENTRENCHED PROVISIONS 290\.", r"AMENDMENTOFNON-ENTRENCHED PROVISIONS 291")],
}


def passage(text, start, end):
    """Return the text from the start pattern up to the end pattern."""
    first = re.search(start, text)
    if not first:
        raise ValueError(f"Start not found in WIPO text: {start}")
    last = re.search(end, text[first.start():])
    if not last:
        raise ValueError(f"End not found in WIPO text: {end}")
    return text[first.start(): first.start() + last.start()]


def words(text):
    """Return lowercase words without accents or clause labels."""
    text = unicodedata.normalize("NFKD", text.lower().replace("\u00ad", " "))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"\(\s*\w{1,4}\s*\)", " ", text)  # drop clause labels such as (1) or (iv)
    return re.findall(r"[a-z0-9]+", text)


def differences(constitute, wipo):
    """Yield (words before, Constitute words, WIPO words) for each difference."""
    a, b = words(constitute), words(wipo)
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        # Skip pure spacing differences such as "ofParliament".
        if op != "equal" and "".join(a[i1:i2]) != "".join(b[j1:j2]):
            yield " ".join(a[max(0, i1 - 3):i1]), " ".join(a[i1:i2]), " ".join(b[j1:j2])


def main():
    """Print the differences for every Article in PASSAGES."""
    wipo = WIPO.read_text(encoding="utf-8")
    records = [json.loads(line) for line in ARTICLES.read_text(encoding="utf-8").splitlines()]
    articles = {r["metadata"]["number"]: r["text"].split("\n\n", 1)[1]
                for r in records if r["metadata"]["kind"] == "article"}
    for number, spans in PASSAGES.items():
        reference = "\n".join(passage(wipo, *span) for span in spans)
        print(f"\n## Article {number}")
        for before, ours, theirs in differences(articles[number], reference):
            print(f"  after '{before}': Constitute [{ours}] | WIPO [{theirs}]")


if __name__ == "__main__":
    main()
