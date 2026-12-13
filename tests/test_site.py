"""Browser tests (system Chrome through Playwright) on a phone-size window, 390x844.
Run: python3 tests/test_site.py [url]       default: a local server on site/
Pass the live URL to test the deployed site, e.g. https://abudzinski9.github.io/recipe-book/
Checks, for every recipe and every size: all the text the data says belongs there is on the page,
text that belongs to another size or another recipe is not, and nothing scrolls sideways.
"""
import functools
import http.server
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import recipelib  # noqa: E402

failures = []
counts = {"atoms": 0, "pages": 0}


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" | " + detail) if detail else ""))
    if not ok:
        failures.append(name)


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


url = sys.argv[1] if len(sys.argv) > 1 else None
server = None
if not url:
    handler = functools.partial(Quiet, directory=os.path.join(ROOT, "site"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % server.server_address[1]
if not url.endswith("/"):
    url += "/"

data = json.load(open(os.path.join(ROOT, "site", "data", "recipes.json"), encoding="utf-8"))

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_selector(".list a")

    # List view: grouped by category, every recipe listed, no recipe body shown.
    heads = page.eval_on_selector_all("h2.cat", "e=>e.map(x=>x.textContent)")
    check("list groups by category, in source order", heads == [c["name"] for c in data["categories"]], str(heads))
    listed = page.eval_on_selector_all(".list a", "e=>e.map(x=>x.childNodes[0].textContent)")
    check("every recipe is listed", sorted(listed) == sorted(r["name"] for r in data["recipes"]), "%d listed" % len(listed))
    check("list view shows no recipe card", page.locator("article.card").count() == 0)
    check("footer says Recipes as of <source date>", page.inner_text("#asof") == "Recipes as of " + data["as_of"], page.inner_text("#asof"))
    check("no sideways scroll on the list", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))

    all_names = [r["name"] for r in data["recipes"]]
    for r in data["recipes"]:
        for v in r["variants"]:
            hash_ = "#" + r["id"] + ("/" + v["id"] if len(r["variants"]) > 1 else "")
            page.goto(url + hash_)
            page.reload()
            page.wait_for_selector("article.card")
            counts["pages"] += 1
            text = norm(page.inner_text("article.card") + " " + page.eval_on_selector("article.card", "e=>e.textContent"))
            label = "%s / %s" % (r["id"], v["id"])
            expected = [a for a in recipelib.recipe_atoms(r, v["id"])]
            missing = [a for a in expected if norm(a) not in text]
            counts["atoms"] += len(expected)
            check("deep link %s shows all %d text pieces" % (label, len(expected)), not missing, str(missing[:3]))
            # Text that only another size has must not be on the page.
            mine = set(expected)
            others = set()
            for o in r["variants"]:
                if o["id"] != v["id"]:
                    others.update(recipelib.block_atoms(o["blocks"]) + ([o["label"]] if o["label"] else []))
            for s in r["shared"]:
                if s["sizes"] is not None and v["id"] not in s["sizes"]:
                    others.update(recipelib.block_atoms(s["blocks"]))
            pieces = set(norm(x) for x in page.eval_on_selector_all("article.card :is(li,td,th,p,h3,summary,strong)", "e=>e.map(x=>x.textContent)"))
            leak = [a for a in others - mine if norm(a) in pieces]
            check("only the selected size shows for %s" % label, not leak, str(leak[:3]))
            body = norm(page.inner_text("main"))
            other_recipes = [n for n in all_names if n != r["name"] and n in body]
            check("only the selected recipe shows for %s" % label, not other_recipes, str(other_recipes))
            check("%s: no sideways scroll at 390 px" % label, page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            if len(r["variants"]) > 1:
                pressed = page.eval_on_selector_all(".sizes button[aria-pressed=true]", "e=>e.map(x=>x.textContent)")
                check("%s: the selected size button is pressed" % label, pressed == [v["label"]], str(pressed))

    # Size buttons switch sizes without leaving the recipe; back works.
    page.goto(url + "#clubhouse-pasta")
    page.wait_for_selector(".sizes button")
    page.click(".sizes button:nth-child(2)")
    t = page.inner_text("article.card")
    check("tapping a size button shows that size", "481 g" in t and "172.5 g" not in t)
    page.click(".sizes button:nth-child(1)")
    t = page.inner_text("article.card")
    check("tapping the first size button switches back", "172.5 g" in t and "481 g" not in t)
    page.click("a.back")
    page.wait_for_selector(".list a")
    check("back link returns to the list", page.locator("article.card").count() == 0 and page.locator(".list a").count() == len(data["recipes"]))
    page.click(".list a >> nth=0")
    page.wait_for_selector("article.card")
    page.go_back()
    page.wait_for_selector(".list a")
    check("browser Back returns to the list", page.locator("article.card").count() == 0)
    page.goto(url + "#no-such-recipe")
    page.reload()
    page.wait_for_selector(".list a")
    check("unknown #id falls back to the list", page.locator(".list a").count() == len(data["recipes"]))
    check("no JavaScript errors", not errors, str(errors))

    # Desktop width: still one recipe only.
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(url + "#mango-margarita/pitcher")
    page.reload()
    page.wait_for_selector("article.card")
    check("1280 px: no sideways scroll", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    browser.close()

print("\n%d page loads, %d text pieces checked on pages" % (counts["pages"], counts["atoms"]))
print("%d failure(s)" % len(failures))
if server:
    server.shutdown()
sys.exit(1 if failures else 0)
