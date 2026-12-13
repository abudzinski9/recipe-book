// Recipe book viewer. All recipe text comes from data/recipes.json (built from the source file).
// Nothing here computes or rewrites an amount: sizes and numbers are shown exactly as the data has them.
(function () {
  "use strict";
  var app = document.getElementById("app");
  var data = null;

  function el(tag, attrs, children) {
    var e = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { e.appendChild(c); });
    return e;
  }

  // Inline **bold** only. Everything is set with textContent, never innerHTML.
  function inline(parent, text) {
    text.split(/(\*\*[^*]+\*\*)/).forEach(function (part) {
      if (!part) return;
      if (part.slice(0, 2) === "**" && part.slice(-2) === "**") {
        parent.appendChild(el("strong", { text: part.slice(2, -2) }));
      } else {
        parent.appendChild(document.createTextNode(part));
      }
    });
    return parent;
  }

  function renderBlock(b) {
    var node;
    if (b.type === "table") {
      node = el("table");
      var thead = el("thead"), hr = el("tr");
      b.header.forEach(function (h) { hr.appendChild(el("th", { scope: "col", text: h })); });
      thead.appendChild(hr); node.appendChild(thead);
      var tb = el("tbody");
      b.rows.forEach(function (r) {
        var tr = el("tr");
        r.forEach(function (c) { tr.appendChild(el("td", { text: c })); });
        tb.appendChild(tr);
      });
      node.appendChild(tb);
    } else if (b.type === "ul" || b.type === "ol") {
      node = el(b.type);
      b.items.forEach(function (t) { node.appendChild(inline(el("li"), t)); });
    } else if (b.type === "h") {
      node = el("h3", { text: b.text });
    } else {
      node = inline(el("p"), b.text);
    }
    return node;
  }

  function renderBlocks(parent, blocks) {
    blocks.forEach(function (b) { parent.appendChild(renderBlock(b)); });
  }

  function findRecipe(id) {
    for (var i = 0; i < data.recipes.length; i++) if (data.recipes[i].id === id) return data.recipes[i];
    return null;
  }

  function renderList() {
    document.title = "Recipe book";
    app.textContent = "";
    data.categories.forEach(function (c) {
      app.appendChild(el("h2", { class: "cat", text: c.name }));
      var ul = el("ul", { class: "list" });
      c.recipes.forEach(function (id) {
        var r = findRecipe(id);
        var a = el("a", { href: "#" + r.id, text: r.name });
        if (r.variants.length > 1) {
          a.appendChild(el("small", { text: r.variants.map(function (v) { return v.label; }).join(" · ") }));
        }
        ul.appendChild(el("li", null, [a]));
      });
      app.appendChild(ul);
    });
  }

  function renderRecipe(r, sizeId) {
    document.title = r.name + " · Recipe book";
    app.textContent = "";
    app.appendChild(el("a", { class: "back", href: "#", text: "← All recipes" }));
    var card = el("article", { class: "card", id: "recipe-" + r.id });
    card.appendChild(el("h2", { text: r.name }));
    (r.intro || []).forEach(function (b) { card.appendChild(renderBlock(b)); });
    var current = r.variants.filter(function (v) { return v.id === sizeId; })[0] || r.variants[0];
    if (r.variants.length > 1) {
      var bar = el("div", { class: "sizes", role: "group", "aria-label": "Size" });
      r.variants.forEach(function (v) {
        var btn = el("button", { type: "button", "data-size": v.id, text: v.label });
        btn.setAttribute("aria-pressed", v.id === current.id ? "true" : "false");
        btn.addEventListener("click", function () {
          history.replaceState(null, "", "#" + r.id + "/" + v.id);
          renderRecipe(r, v.id);
        });
        bar.appendChild(btn);
      });
      card.appendChild(bar);
    }
    var body = el("section", { class: "block", id: "size-" + current.id });
    renderBlocks(body, current.blocks);
    card.appendChild(body);
    var shared = (r.shared || []).filter(function (s) { return !s.sizes || s.sizes.indexOf(current.id) >= 0; });
    if (shared.length) {
      var sh = el("div", { class: "shared" });
      shared.forEach(function (s) {
        var d = el("details");
        d.appendChild(el("summary", { text: s.title }));
        renderBlocks(d, s.blocks);
        sh.appendChild(d);
      });
      card.appendChild(sh);
    }
    if ((r.notes || []).length) {
      var nt = el("section", { class: "notes" });
      renderBlocks(nt, r.notes);
      card.appendChild(nt);
    }
    app.appendChild(card);
    window.scrollTo(0, 0);
  }

  function route() {
    if (!data) return;
    var h = decodeURIComponent(location.hash.replace(/^#/, ""));
    var parts = h.split("/");
    var r = parts[0] ? findRecipe(parts[0]) : null;
    if (r) renderRecipe(r, parts[1]); else renderList();
  }

  fetch("data/recipes.json", { cache: "no-cache" })
    .then(function (res) { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
    .then(function (d) {
      data = d;
      document.getElementById("asof").textContent = "Recipes as of " + d.as_of;
      route();
    })
    .catch(function (e) {
      app.textContent = "";
      app.appendChild(el("p", { class: "err", text: "Could not load the recipes (" + e.message + ")." }));
    });
  window.addEventListener("hashchange", route);
})();
