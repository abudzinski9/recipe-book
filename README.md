# Recipe book

A phone-first recipe website: pick a recipe, see only that recipe, switch between the sizes the source lists. Recipes only; nothing personal.

- Live site: https://abudzinski9.github.io/recipe-book/
- Repo: https://github.com/abudzinski9/recipe-book (public on purpose)
- Status: see the end of this file.

## Why it exists

A public, phone-friendly page for the household's recipes, set up like the Turtle-Flambeau Flowage tracker site (static site in `site/`, Pages deployed by a workflow). Requested Dec 13, 2026. The owner chose a public repo and public Pages. Who asked, and the exact words, are in the project folder's private README (not in this repo).

## Where the data comes from

The recipe content comes from a separate recipe source file kept outside this repo (`recipe-book.md`). Every number and unit is copied exactly. Nothing is computed, scaled or rounded here. The sizes on each recipe are only the sizes the source lists.

The build strips lines that do not belong on a public site (cook dates and ratings, quoted opinions, one dated bake log, and one heading's wording). The generic rules are in `SANITIZE_RULES` in `scripts/build.py`; the rest are kept in a local file that is not in this repo. A raw build refuses to run without that file. The cleaned copy is `source/recipe-book.clean.md`. The raw file and the removed lines stay out of this repo.

## How to build and test

```
python3 scripts/build.py              # raw source -> source/recipe-book.clean.md -> site/data/recipes.json
python3 scripts/build.py --from-clean # rebuild from the cleaned copy only (no raw file needed)
python3 tests/test_data.py            # every text piece and number in the source is in the data, verbatim
python3 tests/test_site.py            # browser test at 390x844 (needs: pip install playwright, system Chrome)
python3 tests/test_site.py https://abudzinski9.github.io/recipe-book/   # same test on the live site
python3 scripts/screenshots.py . local media-proof   # screenshots (pass the live URL instead of "local")
```

`as_of` (the footer date) is the modified date of the raw source file. Change the recipes by changing the source file, rerun the build, commit. A push to `main` that touches `site/` deploys through `.github/workflows/pages.yml`.

## Files

- `site/`: index.html, style.css, app.js, data/recipes.json (generated). Plain HTML, CSS and JS, no framework.
- `scripts/recipelib.py`: parser. `scripts/build.py`: sanitizer and builder.
- `tests/`: data test and browser test.
- `CUT-2026-12-13.md`: acceptance criteria and results.
- `media-proof/`: screenshots of the live site.

## Style

Trebuchet MS, accent #da2c3f, deep reds and blues. Scope line: recipes only, as listed in the source at the date in the footer.

## Status

Live since Dec 13, 2026, about 4:15 PM CT (commit a28d6a4). 8 recipes, 13 sizes. Tests: tests/test_data.py 115 PASS, tests/test_site.py 0 failures on the live URL. All six criteria in CUT-2026-12-13.md: PASS. Display code audit by Lemon: requested, not yet done.
