(function () {
  // Tabs for /investors/. Panels: #emails (default), #directory, #x-investors. Old #inv-app links open the directory tab.
  var bar = document.getElementById("hub-tabs");
  if (!bar) return;
  var tabs = [].slice.call(bar.querySelectorAll(".hub-tab"));
  var ids = tabs.map(function (t) { return t.getAttribute("href").slice(1); });
  function show(id) {
    ids.forEach(function (k) {
      var p = document.getElementById(k); if (p) p.hidden = k !== id;
    });
    tabs.forEach(function (t) {
      var on = t.getAttribute("href") === "#" + id;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
    });
  }
  function fromHash(scroll) {
    var h = ""; try { h = decodeURIComponent(location.hash.slice(1)); } catch (e) {}
    if (h === "inv-app") h = "directory";
    if (!h) { show("emails"); return; }
    if (ids.indexOf(h) === -1) return; // e.g. #investors-top: keep the current tab
    show(h);
    if (scroll) bar.scrollIntoView();
  }
  tabs.forEach(function (t) {
    t.addEventListener("click", function (ev) {
      ev.preventDefault();
      var id = t.getAttribute("href").slice(1);
      show(id);
      if (history.replaceState) history.replaceState(null, "", "#" + id); else location.hash = id;
    });
    t.addEventListener("keydown", function (ev) {
      var i = tabs.indexOf(t), n = ev.key === "ArrowRight" ? i + 1 : ev.key === "ArrowLeft" ? i - 1 : -1;
      if (n < 0) return;
      n = (n + tabs.length) % tabs.length; tabs[n].focus(); tabs[n].click(); ev.preventDefault();
    });
  });
  window.addEventListener("hashchange", function () { fromHash(true); });
  fromHash(!!location.hash);
})();
