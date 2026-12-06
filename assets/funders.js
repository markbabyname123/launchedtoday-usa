(function () {
  var list = document.getElementById("fd-list");
  if (!list) return;
  var cards = [].slice.call(list.querySelectorAll(".inv-card"));
  var q = document.getElementById("fd-q");
  var typ = document.getElementById("fd-ty");
  var st = document.getElementById("fd-st");
  var secBox = document.getElementById("fd-sec");
  var stgBox = document.getElementById("fd-stg");
  var count = document.getElementById("fd-count");
  var empty = document.getElementById("fd-empty");
  var reset = document.getElementById("fd-reset");

  function selected(box) {
    if (!box) return [];
    return [].slice.call(box.querySelectorAll(".chip[aria-pressed='true']")).map(function (b) { return b.getAttribute("data-val"); });
  }

  function apply() {
    var query = (q && q.value || "").trim().toLowerCase();
    var typeVal = typ && typ.value || "";
    var stVal = st && st.value || "";
    var secs = selected(secBox);
    var stgs = selected(stgBox);
    var n = 0;
    cards.forEach(function (card) {
      var hay = (card.getAttribute("data-q") || "").toLowerCase();
      var ok = true;
      if (query && hay.indexOf(query) === -1) ok = false;
      if (ok && typeVal && (card.getAttribute("data-ty") || "") !== typeVal) ok = false;
      if (ok && stVal && (card.getAttribute("data-st") || "") !== stVal) ok = false;
      if (ok && secs.length) {
        var have = (card.getAttribute("data-sec") || "").split("|");
        if (!secs.every(function (s) { return have.indexOf(s) !== -1; })) ok = false;
      }
      if (ok && stgs.length) {
        var haveStg = (card.getAttribute("data-stg") || "").split("|");
        if (!stgs.every(function (s) { return haveStg.indexOf(s) !== -1; })) ok = false;
      }
      card.hidden = !ok;
      if (ok) n += 1;
    });
    if (count) {
      var total = cards.length;
      count.textContent = n === total ? (n + " funders") : (n + " of " + total + " funders");
    }
    if (empty) empty.hidden = n !== 0;
  }

  function onChip(e) {
    var b = e.target.closest(".chip");
    if (!b) return;
    b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") === "true" ? "false" : "true");
    apply();
  }

  if (q) q.addEventListener("input", apply);
  if (typ) typ.addEventListener("change", apply);
  if (st) st.addEventListener("change", apply);
  if (secBox) secBox.addEventListener("click", onChip);
  if (stgBox) stgBox.addEventListener("click", onChip);
  if (reset) reset.addEventListener("click", function () {
    if (q) q.value = "";
    if (typ) typ.value = "";
    if (st) st.value = "";
    [secBox, stgBox].forEach(function (box) {
      if (!box) return;
      [].slice.call(box.querySelectorAll(".chip")).forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
    });
    apply();
  });
  apply();
})();
