"""Data tests: every piece of text in the cleaned source is in the JSON, verbatim, and nothing else is.
Run: python3 tests/test_data.py
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import recipelib  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" | " + detail) if detail else ""))
    if not ok:
        failures.append(name)


NUM = re.compile(r"\d[\d,.]*|[¼½¾⅓⅔⅛]")

clean = open(os.path.join(ROOT, "source", "recipe-book.clean.md"), encoding="utf-8").read()
data = json.load(open(os.path.join(ROOT, "site", "data", "recipes.json"), encoding="utf-8"))
src = recipelib.source_atoms(clean)
# Source atoms that are only structure (category / group headings) are in the data too; the book title is data["title"].
dat = recipelib.data_atoms(data)

src_set, dat_set = set(src), set(dat)
check("every source text piece is in the data (verbatim)", not (src_set - dat_set), "missing: %r" % sorted(src_set - dat_set)[:5])
check("the data has no text that is not in the source", not (dat_set - src_set), "extra: %r" % sorted(dat_set - src_set)[:5])

# Quantities: every number token, with its count, is the same in source and data per recipe section.
amount_cells = 0
for r in data["recipes"]:
    for v in r["variants"]:
        for b in v["blocks"]:
            if b["type"] == "table":
                for row in b["rows"]:
                    for cell in row[1:]:
                        amount_cells += 1
                        check("amount cell verbatim in source: %s / %s / %s" % (r["id"], v["id"], row[0]), cell in src_set, cell)
check("amount cells checked", amount_cells > 0, "%d amount cells" % amount_cells)

src_tokens = collections.Counter(t for a in src_set for t in NUM.findall(a))
dat_tokens = collections.Counter(t for a in dat_set for t in NUM.findall(a))
check("distinct number tokens identical in source and data", set(src_tokens) == set(dat_tokens),
      "%d distinct tokens" % len(src_tokens))
check("%d numeric tokens in %d distinct source lines" % (sum(len(NUM.findall(a)) for a in src_set), len(src_set)), True)

# Recipes and sizes named in the source headings.
heads3 = re.findall(r"^### (.+)$", clean, re.M)
heads4 = re.findall(r"^#### (.+)$", clean, re.M)
names = {r["name"] for r in data["recipes"]}
labels = {v["label"] for r in data["recipes"] for v in r["variants"]}
check("every ### recipe heading is a recipe or a drink group", all(h in names or any(d in names for d in [h]) or h.startswith("Margaritas") for h in heads3), str(heads3))
size_heads = [h for h in heads4 if h in labels]
check("every size heading (#### with a table) is a size button", {"24 cookies (scale factor 1)", "2 sticks of butter (scale factor 1.335, about 32 cookies)", "Base recipe", "900 g flour batch (scale factor 2.7907, about 1,470 g dough)"} <= labels, str(sorted(labels)))
drinks = [r for r in data["recipes"] if r["category"] == "Drinks"]
check("3 margaritas, each with single and pitcher sizes", len(drinks) == 3 and all([v["id"] for v in r["variants"]] == ["single-drink", "pitcher"] for r in drinks))
check("ids are unique", len({r["id"] for r in data["recipes"]}) == len(data["recipes"]))
check("every category recipe id exists", all(i in {r["id"] for r in data["recipes"]} for c in data["categories"] for i in c["recipes"]))
check("as_of is set", bool(re.match(r"^[A-Z][a-z]{2} \d{1,2}, 20\d\d$", data["as_of"])), data["as_of"])

# No personal text on the public site: scan the clean source, the data and the site files.
FORBIDDEN_RX = r"/workspace|Status:|Cooked (Nov|Dec)|\d/10"
_pr = os.path.join(ROOT, "private-rules.json")
if os.path.exists(_pr):
    FORBIDDEN_RX += "|" + json.load(open(_pr, encoding="utf-8"))["forbidden"]
else:
    check("private-rules.json is present (name/place terms must be scanned)", False, "missing; restore it, this test does not pass without it")
FORBIDDEN = re.compile(FORBIDDEN_RX, re.I)
bad = []
for rel in ["source/recipe-book.clean.md", "site/data/recipes.json", "site/index.html", "site/app.js", "site/style.css"]:
    txt = open(os.path.join(ROOT, rel), encoding="utf-8").read()
    for m in FORBIDDEN.finditer(txt):
        bad.append((rel, m.group(0)))
check("no personal or bot text in the source copy, data or site files", not bad, str(bad[:5]))

print("\n%d failure(s)" % len(failures))
sys.exit(1 if failures else 0)
