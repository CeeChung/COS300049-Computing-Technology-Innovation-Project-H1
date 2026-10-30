# collect genuine human-written text that is not plain English, for the multilingual cost check in costs.py
# usage, from the backend folder:
#   python security/evasion/collect_multilingual.py
# fetches the lead section of a fixed list of Wikipedia articles (human-written, CC BY-SA 4.0) through the
# public MediaWiki API and writes security/evasion/data/multilingual_human.csv (committed, so the check is repeatable).
# two groups:
#   native  - whole paragraphs in other languages and scripts (Cyrillic, Greek, Armenian, Georgian, Arabic, CJK ...)
#   quoted  - English paragraphs that quote a name in its own script, e.g. "Moscow (Москва)", which is the case
#             the defence could get wrong, because it rewrites look-alike letters mixed into Latin text

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "multilingual_human.csv"
HEADERS = {"User-Agent": "COS30049-student-project/1.0 (evasion defence cost check)"}

NATIVE = [
    ("ru", "Москва"), ("ru", "Пушкин, Александр Сергеевич"), ("ru", "Байкал"), ("uk", "Київ"),
    ("bg", "София"), ("sr", "Београд"), ("be", "Мінск"), ("kk", "Алматы"), ("mn", "Улаанбаатар"),
    ("el", "Αθήνα"), ("el", "Σωκράτης"), ("hy", "Երևան"), ("ka", "თბილისი"), ("ar", "القاهرة"),
    ("he", "ירושלים"), ("fa", "تهران"), ("hi", "दिल्ली"), ("bn", "ঢাকা"), ("th", "กรุงเทพมหานคร"),
    ("zh", "北京市"), ("ja", "東京都"), ("ko", "서울특별시"), ("vi", "Hà Nội"), ("tr", "İstanbul"),
    ("pl", "Warszawa"), ("cs", "Praha"), ("fr", "Paris"), ("de", "Berlin"), ("es", "Madrid"),
    ("pt", "Lisboa"),
]
QUOTED = [
    "Moscow", "Saint Petersburg", "Kyiv", "Minsk", "Sofia", "Belgrade", "Skopje", "Almaty", "Athens",
    "Thessaloniki", "Yerevan", "Tbilisi", "Alexander Pushkin", "Leo Tolstoy", "Pyotr Ilyich Tchaikovsky",
    "Nikola Tesla", "Socrates", "Lake Baikal", "Cyrillic script", "Greek alphabet",
]


def intro(lang, title):
    # the plain-text lead section; unlike the REST summary it keeps parentheses such as "(Russian: Москва)"
    params = {"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1,
              "format": "json", "titles": title}
    url = f"https://{lang}.wikipedia.org/w/api.php?{urllib.parse.urlencode(params)}"
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as r:
                page = next(iter(json.load(r)["query"]["pages"].values()))
            text = page.get("extract", "").strip()[:2000]  # the lead is enough; cap very long ones
            return text, f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(page.get('title', title).replace(' ', '_'))}"
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(5 * (attempt + 1))  # rate limited: wait longer each time
    raise RuntimeError("still rate limited after 5 tries")


def main():
    rows = []
    for group, items in (("native", NATIVE), ("quoted", [("en", t) for t in QUOTED])):
        for lang, title in items:
            try:
                text, page = intro(lang, title)
            except Exception as e:  # one missing article should not stop the rest
                print(f"skipped {lang}:{title} ({e})")
                continue
            if text:
                rows.append({"id": f"{group}-{lang}-{len(rows) + 1:02d}", "language": lang, "group": group,
                             "text": text, "source": page})
            time.sleep(1)  # be polite to the API
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "language", "group", "text", "source"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} texts to {OUT}")


if __name__ == "__main__":
    main()
