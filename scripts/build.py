"""Build site/data/recipes.json from the recipe source.

  python3 scripts/build.py                      # raw source -> cleaned copy -> JSON
  python3 scripts/build.py --from-clean         # rebuild from the tracked cleaned copy only

The raw source (the recipe source file) holds notes that must not go on
a public site: cook dates and ratings, quoted opinions, a personal bake log. SANITIZE_RULES removes
exactly those lines and prints each removed line to stdout only (never written to the repo).
No amount is ever changed, rounded or recomputed.
"""
import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recipelib  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAW_DEFAULT = "/workspace/recipes/recipe-book.md"
CLEAN = os.path.join(ROOT, "source", "recipe-book.clean.md")
OUT = os.path.join(ROOT, "site", "data", "recipes.json")

# (name, regex on a whole line, action). "drop" removes the line; "cut" deletes the matched text only.
SANITIZE_RULES = [
    ("status line (cook dates, ratings)", r"^\*\*Status:\*\*", "drop"),
    ("book-level count and status line", r"^(\d+ recipes in \d+ categories\.|Status and ratings as recorded\.)", "drop"),
    ("quoted rating", r"^- \"\d+/10", "drop"),
]
# Personal phrases live in private-rules.json (gitignored, never pushed): {"sanitize": [[name, regex, "drop"|"cut"]], "forbidden": "regex"}
PRIVATE_RULES = os.path.join(ROOT, "private-rules.json")
if os.path.exists(PRIVATE_RULES):
    SANITIZE_RULES += [tuple(x) for x in json.load(open(PRIVATE_RULES, encoding="utf-8"))["sanitize"]]


def sanitize(raw):
    out, removed = [], []
    for ln in raw.splitlines():
        keep = ln
        for name, rx, action in SANITIZE_RULES:
            if re.search(rx, keep):
                if action == "drop":
                    removed.append((name, ln))
                    keep = None
                    break
                new = re.sub(rx, "", keep)
                removed.append((name, ln + "  =>  " + new))
                keep = new
        if keep is not None:
            out.append(keep)
    return "\n".join(out) + "\n", removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=RAW_DEFAULT)
    ap.add_argument("--from-clean", action="store_true")
    ap.add_argument("--as-of", help="override the footer date, e.g. 'Dec 13, 2026'")
    a = ap.parse_args()
    if a.from_clean:
        clean = open(CLEAN, encoding="utf-8").read()
        as_of = a.as_of
        if not as_of:
            old = json.load(open(OUT, encoding="utf-8"))
            as_of = old["as_of"]
    else:
        # Fail closed: a raw build without the private rules would publish lines that must be stripped.
        if not os.path.exists(PRIVATE_RULES):
            sys.exit("REFUSING raw build: private-rules.json is missing, so private lines would not be stripped. "
                     "Restore that file, or use --from-clean.")
        raw = open(a.source, encoding="utf-8").read()
        clean, removed = sanitize(raw)
        os.makedirs(os.path.dirname(CLEAN), exist_ok=True)
        open(CLEAN, "w", encoding="utf-8").write(clean)
        for name, ln in removed:
            print("removed [%s]: %s" % (name, ln))
        print("removed %d line(s)" % len(removed))
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(a.source))
        as_of = a.as_of or "%s %d, %d" % (mtime.strftime("%b"), mtime.day, mtime.year)
    data = recipelib.parse_source(clean)
    data["as_of"] = as_of
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("recipes: %d, sizes: %d, as_of: %s" % (len(data["recipes"]), sum(len(r["variants"]) for r in data["recipes"]), as_of))


if __name__ == "__main__":
    main()
