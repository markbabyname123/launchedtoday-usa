/* Instant filter + live totals for LaunchedToday data tables. No dependencies. */
(function () {
  function money(n) {
    n = Math.round(n || 0);
    return "$" + n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  function med(a) {
    if (!a.length) return 0;
    a = a.slice().sort(function (x, y) { return x - y; });
    var m = Math.floor(a.length / 2);
    return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }
  function setup(box) {
    var table = document.getElementById(box.getAttribute("data-filter-table"));
    if (!table || !table.tBodies.length) return;
    var rows = Array.prototype.slice.call(table.tBodies[0].rows);
    var q = box.querySelector("input[name=q]");
    var min = box.querySelector("input[name=min]");
    var sels = Array.prototype.slice.call(box.querySelectorAll("select[data-key]"));
    var one = box.getAttribute("data-one") || "row", many = box.getAttribute("data-many") || "rows";
    var out = {};
    ["n", "sum", "med", "avg"].forEach(function (k) { out[k] = box.querySelector("[data-out=" + k + "]"); });
    function run() {
      var words = (q && q.value || "").toLowerCase().split(/\s+/).filter(Boolean);
      var lo = parseFloat(min && min.value) || 0;
      var picks = sels.map(function (s) { return [s.getAttribute("data-key"), s.value]; });
      var amts = [], sum = 0;
      rows.forEach(function (r) {
        var t = r.getAttribute("data-t") || "";
        var a = parseFloat(r.getAttribute("data-a")) || 0;
        var ok = a >= lo;
        for (var i = 0; ok && i < words.length; i++) if (t.indexOf(words[i]) < 0) ok = false;
        for (var j = 0; ok && j < picks.length; j++) if (picks[j][1] && r.getAttribute("data-" + picks[j][0]) !== picks[j][1]) ok = false;
        r.hidden = !ok;
        if (ok) { amts.push(a); sum += a; }
      });
      if (out.n) out.n.textContent = amts.length.toLocaleString("en-US") + " " + (amts.length === 1 ? one : many);
      if (out.sum) out.sum.textContent = money(sum);
      if (out.med) out.med.textContent = money(med(amts));
      if (out.avg) out.avg.textContent = money(amts.length ? sum / amts.length : 0);
    }
    box.addEventListener("input", run);
    box.addEventListener("change", run);
    run();
  }
  function init() { Array.prototype.forEach.call(document.querySelectorAll("[data-filter-table]"), setup); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
