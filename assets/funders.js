(function () {
  var app = document.getElementById("fd-app");
  if (!app) return;
  var PAGE = 60;
  var items = [], view = [], shown = 0;
  var q = document.getElementById("fd-q"), ent = document.getElementById("fd-ent"), typ = document.getElementById("fd-ty"), st = document.getElementById("fd-st");
  var secBox = document.getElementById("fd-sec"), stgBox = document.getElementById("fd-stg");
  var count = document.getElementById("fd-count"), list = document.getElementById("fd-list"), empty = document.getElementById("fd-empty");
  var more = document.getElementById("fd-more"), reset = document.getElementById("fd-reset");
  var emOnly = document.getElementById("fd-em"), emDefault = app.getAttribute("data-only-email") === "1";

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function link(href, text, extra) { var a = el("a", extra || "", text); a.href = href; if (/^https?:/.test(href)) { a.rel = "nofollow noopener"; a.target = "_blank"; } return a; }
  function fill(sel, vals) {
    vals.forEach(function (v) { var o = document.createElement("option"); o.value = v; o.textContent = v; sel.appendChild(o); });
  }
  function chips(box, vals) {
    vals.forEach(function (v) { var b = el("button", "chip", v); b.type = "button"; b.setAttribute("data-val", v); b.setAttribute("aria-pressed", "false"); box.appendChild(b); });
  }
  function uniq(key, multi) {
    var s = {};
    items.forEach(function (i) { (multi ? (i[key] || []) : [i[key]]).forEach(function (v) { if (v) s[v] = 1; }); });
    return Object.keys(s).sort();
  }
  function selected(box) {
    return [].slice.call(box.querySelectorAll(".chip[aria-pressed='true']")).map(function (b) { return b.getAttribute("data-val"); });
  }
  function card(i) {
    var li = el("li", "inv-card");
    var h = el("div", "inv-h"); h.appendChild(el("h3", "", i.n));
    if (i.t) h.appendChild(el("span", "tag t-type", i.t));
    li.appendChild(h);
    if (i.f && i.f !== i.n) li.appendChild(el("p", "inv-role", i.f));
    if (i.foc) li.appendChild(el("p", "inv-facts", i.foc));
    var loc = [i.ci, i.st].filter(Boolean).join(", ");
    if (loc) li.appendChild(el("p", "inv-meta", loc));
    var who = i.e === "Person" && !i.f ? "their own site" : "the firm\u2019s own site";
    var emails = i.em || [];
    if (emails.length) {
      emails.forEach(function (m) {
        var p = el("p", "inv-src");
        p.appendChild(document.createTextNode("Email: "));
        p.appendChild(link("mailto:" + m.a, m.a));
        p.appendChild(document.createTextNode(". Published on " + who + ": "));
        p.appendChild(link(m.u, m.u));
        p.appendChild(document.createTextNode("."));
        li.appendChild(p);
      });
    } else {
      (i.es || []).forEach(function (u) {
        var p = el("p", "inv-src");
        p.appendChild(document.createTextNode("Source: "));
        p.appendChild(link(u, u));
        p.appendChild(document.createTextNode("."));
        li.appendChild(p);
      });
      var p2 = el("p", "inv-src");
      p2.appendChild(link("/investor-database/", "Email in Investor Database"));
      li.appendChild(p2);
    }
    var b = el("div", "inv-btns"); b.appendChild(link(i.w, "Website", "btn-s")); li.appendChild(b);
    return li;
  }
  function renderMore() {
    var end = Math.min(shown + PAGE, view.length), frag = document.createDocumentFragment();
    for (; shown < end; shown++) frag.appendChild(card(view[shown]));
    list.appendChild(frag);
    more.hidden = shown >= view.length;
  }
  function apply() {
    var query = (q.value || "").trim().toLowerCase(), e = ent.value, t = typ.value, s = st.value;
    var secs = selected(secBox), stgs = selected(stgBox), onlyEm = emOnly && emOnly.checked;
    view = items.filter(function (i) {
      if (e && i.e !== e) return false;
      if (t && i.t !== t) return false;
      if (s && i.st !== s) return false;
      if (onlyEm && !(i.em && i.em.length)) return false;
      if (secs.length && !secs.every(function (x) { return (i.sec || []).indexOf(x) !== -1; })) return false;
      if (stgs.length && !stgs.every(function (x) { return (i.stg || []).indexOf(x) !== -1; })) return false;
      if (query && i._q.indexOf(query) === -1) return false;
      return true;
    });
    list.textContent = ""; shown = 0;
    renderMore();
    count.textContent = view.length === items.length ? items.length.toLocaleString("en-US") + " listings" : view.length.toLocaleString("en-US") + " of " + items.length.toLocaleString("en-US") + " listings";
    empty.hidden = view.length !== 0;
  }
  function onChip(ev) {
    var b = ev.target.closest(".chip"); if (!b) return;
    b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") === "true" ? "false" : "true");
    apply();
  }
  fetch("/funders/data.json").then(function (r) { return r.json(); }).then(function (d) {
    items = d.items;
    items.forEach(function (i) {
      var extras = (i.em || []).map(function (m) { return m.a; });
      i._q = [i.n, i.f, i.t, i.foc, i.ci, i.st, i.w].concat(extras).join(" ").toLowerCase();
    });
    fill(typ, uniq("t")); fill(st, uniq("st")); chips(secBox, uniq("sec", true)); chips(stgBox, uniq("stg", true));
    q.addEventListener("input", apply);
    if (emOnly) emOnly.addEventListener("change", apply);
    [ent, typ, st].forEach(function (x) { x.addEventListener("change", apply); });
    secBox.addEventListener("click", onChip); stgBox.addEventListener("click", onChip);
    more.addEventListener("click", renderMore);
    reset.addEventListener("click", function () {
      q.value = ""; ent.value = ""; typ.value = ""; st.value = ""; if (emOnly) emOnly.checked = emDefault;
      [].slice.call(app.querySelectorAll(".chip")).forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
      apply();
    });
    apply();
  }).catch(function () { count.textContent = "The directory could not be loaded. Reload the page to try again."; });
})();
