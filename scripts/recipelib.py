"""Parse the recipe source (markdown) into plain data. Nothing here computes or rewrites an amount.

Source shape (recipe-book.md):
  # Title
  ## Category
  ### Recipe
  #### Size heading + ingredient table     -> one size (button) of the recipe
  **Bold line**                            -> a small heading inside a recipe
  **Notes** ... (to the end of the recipe) -> notes shown under every size
Special case: a "####" section whose table has 3 or more columns is one drink with one size per
amount column (Single drink / Pitcher). The "####" sections without a table (Method, Rims, ...)
are shared by the drinks of that "###" group. Bold headings inside them that start with a size
word (Single..., Pitcher...) show only for that size.
Text is kept verbatim except markdown pipes, list markers and ** are removed.
"""
import re

BOLD_ONLY = re.compile(r"^\*\*([^*]+)\*\*$")
SEP_CELL = re.compile(r":?-{3,}:?")


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "x"


def size_id(label):
    return slug(re.split(r"[(:]", label)[0])


def strip_md(s):
    return s.replace("**", "").strip()


def parse_blocks(lines):
    """Lines -> block dicts: table, ol, ul, h (a bold-only line) or p (one line)."""
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s or s == "---":
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            rows = [r for r in rows if not all(SEP_CELL.fullmatch(c) for c in r)]
            blocks.append({"type": "table", "header": rows[0], "rows": rows[1:]})
            continue
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            blocks.append({"type": "ol", "items": items})
            continue
        if re.match(r"^-\s+", s):
            items = []
            while i < len(lines) and re.match(r"^-\s+", lines[i].strip()):
                items.append(re.sub(r"^-\s+", "", lines[i].strip()))
                i += 1
            blocks.append({"type": "ul", "items": items})
            continue
        m = BOLD_ONLY.match(s)
        if m:
            blocks.append({"type": "h", "text": m.group(1).strip()})
        else:
            blocks.append({"type": "p", "text": s})
        i += 1
    return blocks


def split_notes(blocks):
    """(blocks before **Notes**, blocks from **Notes** on)."""
    for k, b in enumerate(blocks):
        if b["type"] == "h" and b["text"] == "Notes":
            return blocks[:k], blocks[k:]
    return blocks, []


def split_by_heading(lines, prefix):
    """Split lines at headings that start with prefix (e.g. '#### '). -> (head_lines, [(title, lines)])."""
    head, parts, cur = [], [], None
    for ln in lines:
        if ln.startswith(prefix):
            cur = (ln[len(prefix):].strip(), [])
            parts.append(cur)
        elif cur is None:
            head.append(ln)
        else:
            cur[1].append(ln)
    return head, parts


def first_table(blocks):
    for b in blocks:
        if b["type"] == "table":
            return b
    return None


def shared_entries(title, blocks, variants):
    """Shared section -> entries; groups headed by a size word are limited to that size."""
    groups = []  # (sizes or None, blocks)
    cur_sizes, cur = None, []
    started = False
    for b in blocks:
        if b["type"] == "h":
            first = slug(b["text"]).split("-")[0]
            m = [v["id"] for v in variants if v["id"].split("-")[0] == first]
            if started and (m or None) == cur_sizes:
                cur.append(b)
                continue
            if cur:
                groups.append((cur_sizes, cur))
            cur_sizes, cur = (m or None), [b]
            started = True
        else:
            cur.append(b)
    if cur:
        groups.append((cur_sizes, cur))
    # merge neighbours with the same size limit
    out = []
    for sizes, bl in groups:
        if out and out[-1]["sizes"] == sizes:
            out[-1]["blocks"].extend(bl)
        else:
            out.append({"title": title, "blocks": list(bl), "sizes": sizes})
    return out


def parse_source(text):
    lines = text.splitlines()
    title = "Recipe book"
    for ln in lines:
        if ln.startswith("# "):
            title = ln[2:].strip()
            break
    _, cats = split_by_heading(lines, "## ")
    categories, recipes = [], []
    for cat_name, cat_lines in cats:
        _, recs = split_by_heading(cat_lines, "### ")
        ids = []
        for rec_name, rec_lines in recs:
            _, subs = split_by_heading(rec_lines, "#### ")
            head_lines = split_by_heading(rec_lines, "#### ")[0]
            head = parse_blocks(head_lines)
            parsed_subs = [(t, parse_blocks(l)) for t, l in subs]
            drinks = [(t, b) for t, b in parsed_subs if (first_table(b) and len(first_table(b)["header"]) >= 3)]
            if drinks:
                shared_src = [(t, b) for t, b in parsed_subs if not first_table(b)]
                intro = [{"type": "h", "text": rec_name}] + head
                for dname, dblocks in drinks:
                    tbl = first_table(dblocks)
                    variants = []
                    rest = [b for b in dblocks if b is not tbl]
                    for c in range(1, len(tbl["header"])):
                        variants.append({
                            "id": size_id(tbl["header"][c]), "label": tbl["header"][c],
                            "blocks": [{"type": "table", "header": [tbl["header"][0], tbl["header"][c]],
                                        "rows": [[r[0], r[c]] for r in tbl["rows"]]}] + rest})
                    shared = []
                    for t, b in shared_src:
                        shared.extend(shared_entries(t, b, variants))
                    recipes.append({"id": slug(dname), "name": dname, "category": cat_name, "intro": intro,
                                    "variants": variants, "notes": [], "shared": shared})
                    ids.append(slug(dname))
                continue
            variants = []
            notes = []
            if parsed_subs:
                for k, (t, b) in enumerate(parsed_subs):
                    if k == len(parsed_subs) - 1:
                        b, notes = split_notes(b)
                    variants.append({"id": size_id(t), "label": t, "blocks": b})
                intro = head
            else:
                body, notes = split_notes(head)
                # Lead lines (Yield etc.) come before the first table; the rest is the single size.
                k = next((n for n, b in enumerate(body) if b["type"] == "table"), len(body))
                intro, body = body[:k], body[k:]
                variants.append({"id": "recipe", "label": "", "blocks": body})
            # "**Steps (both sizes)**" (and the blocks up to **Notes**) belongs to every size of the recipe.
            if len(variants) > 1:
                last = variants[-1]["blocks"]
                k = next((n for n, b in enumerate(last) if b["type"] == "h" and "both sizes" in b["text"].lower()), None)
                if k is not None:
                    notes = last[k:] + notes
                    variants[-1]["blocks"] = last[:k]
            recipes.append({"id": slug(rec_name), "name": rec_name, "category": cat_name, "intro": intro,
                            "variants": variants, "notes": notes, "shared": []})
            ids.append(slug(rec_name))
        categories.append({"id": slug(cat_name), "name": cat_name, "recipes": ids})
    return {"title": title, "categories": categories, "recipes": recipes}


def block_atoms(blocks):
    out = []
    for b in blocks:
        if b["type"] == "table":
            out.extend(strip_md(c) for c in b["header"])
            for r in b["rows"]:
                out.extend(strip_md(c) for c in r)
        elif b["type"] in ("ul", "ol"):
            out.extend(strip_md(i) for i in b["items"])
        else:
            out.append(strip_md(b["text"]))
    return out


def recipe_atoms(r, size=None):
    """Every text piece shown on one recipe page for one size (None = all sizes)."""
    out = [r["name"]] + block_atoms(r["intro"])
    for v in r["variants"]:
        if size is None or v["id"] == size:
            if v["label"]:
                out.append(v["label"])
            out.extend(block_atoms(v["blocks"]))
    out.extend(block_atoms(r["notes"]))
    for s in r["shared"]:
        if size is None or s["sizes"] is None or size in s["sizes"]:
            out.append(s["title"])
            out.extend(block_atoms(s["blocks"]))
    return out


def data_atoms(data):
    out = [data["title"]] + [c["name"] for c in data["categories"]]
    for r in data["recipes"]:
        out.extend(recipe_atoms(r))
    return out


def source_atoms(text):
    """Independent line-level reader of the clean source (does not use parse_source):
    every visible text piece, markdown removed."""
    atoms = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s == "---":
            continue
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(SEP_CELL.fullmatch(c) for c in cells):
                continue
            atoms.extend(strip_md(c) for c in cells)
            continue
        s = re.sub(r"^(#{1,6}\s+|\d+\.\s+(?=\S)|-\s+)", "", s)
        atoms.append(strip_md(s))
    return atoms
