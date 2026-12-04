(async function () {
  const status = document.getElementById("status");
  const nav = document.getElementById("nav");
  const out = document.getElementById("out");
  const me = await fetch("/api/me", { credentials: "same-origin" });
  if (me.status === 401) { location.href = "/login/"; return; }
  const data = await me.json();
  if (!me.ok) { status.textContent = data.error || "Could not load your account."; return; }
  const acc = data.access || {};
  const lim = acc.limits || {};
  status.innerHTML = `Signed in as ${esc(data.user.email)}. Plan: <strong>${esc(acc.plan_name || acc.plan)}</strong>`
    + (acc.trial ? ` (Pro trial until ${esc((acc.trial_ends_at || "").slice(0, 10))})` : "")
    + `. Stripe is in ${esc(data.stripe_mode || "test")} mode. Email delivery is ${data.email_sending ? "on" : "off"}.`;
  nav.innerHTML = [
    ["#search", "Search"],
    ["#saved", "Saved searches"],
    ["#export", "CSV export"],
    ["#alerts", "Digests"],
    ["#keys", "API"],
    ["#billing", "Billing"],
    ["/founders/", "Founders directory"],
    ["/pricing/", "Pricing"]
  ].map(([h, l]) => `<a href="${h}">${l}</a>`).join(" ");
  const logout = document.createElement("button");
  logout.className = "btn outline";
  logout.textContent = "Sign out";
  logout.onclick = async () => { await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: "{}" }); location.href = "/"; };
  nav.appendChild(logout);

  out.innerHTML = `
    <section class="block" id="search"><h2>Search the directory</h2>
      <form class="filters" id="sf">
        <input name="q" type="search" placeholder="Company, officer, city">
        <input name="state" placeholder="State (NY)" maxlength="2" style="width:5rem">
        <select name="kind"><option value="">All types</option><option value="raise">Form D filings (Just Raised)</option><option value="launch">Just launched</option></select>
        <button type="submit">Search</button>
      </form>
      <div id="sres" class="small">Search is limited to public facts. Full offering amounts, filing history, and issuer contact fields need Pro (or the trial).</div>
    </section>
    <section class="block" id="saved"><h2>Saved searches</h2><div id="savedbox"></div></section>
    <section class="block" id="export"><h2>CSV export</h2>
      <p class="small">Plus and Pro can download a spreadsheet of public listings. Free accounts see an upgrade note.</p>
      <button class="btn outline" id="exbtn">Download CSV of the current search</button>
      <p class="msg" id="exmsg"></p>
    </section>
    <section class="block" id="alerts"><h2>Digest preferences</h2>
      <p class="small">Email delivery is off, so these preferences are stored but no email is sent yet.</p>
      <form class="authbox" id="af">
        <label>Industries (comma-separated)</label><input name="industries">
        <label>States (e.g. NY, CA)</label><input name="states">
        <label>Keywords</label><input name="keywords">
        <label>Frequency</label><select name="frequency"><option value="daily">Daily</option><option value="weekly">Weekly</option></select>
        <p><label><input type="checkbox" name="enabled" checked> Enabled</label></p>
        <p class="msg" id="amsg"></p>
        <p><button type="submit">Save preferences</button></p>
      </form>
    </section>
    <section class="block" id="keys"><h2>API access</h2><div id="keybox"></div></section>
    <section class="block" id="billing"><h2>Billing</h2>
      <p class="small">Checkout uses Stripe test mode and will not take a real payment until live mode is approved.</p>
      <p>
        <button class="btn" data-plan="plus" data-iv="month">Plus $19 / month</button>
        <button class="btn outline" data-plan="plus" data-iv="year">Plus $190 / year</button>
        <button class="btn" data-plan="pro" data-iv="month">Pro $39 / month</button>
        <button class="btn outline" data-plan="pro" data-iv="year">Pro $390 / year</button>
      </p>
      <p><button class="btn outline" id="portal">Open billing portal</button></p>
      <p class="msg" id="bmsg"></p>
    </section>
    <section class="block" id="danger"><h2>Delete account</h2>
      <form class="authbox" id="df"><label>Password</label><input name="password" type="password" required>
      <p class="msg" id="dmsg"></p><p><button type="submit">Delete my account</button></p></form>
    </section>`;

  function esc(s) { return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  async function api(path, opts) {
    const r = await fetch(path, { credentials: "same-origin", headers: { "content-type": "application/json", ...(opts && opts.headers || {}) }, ...opts });
    const d = await r.json().catch(() => ({}));
    return { r, d };
  }

  document.getElementById("sf").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const q = new URLSearchParams([...fd.entries()].filter(([, v]) => v));
    const { r, d } = await api("/api/search?" + q.toString());
    const box = document.getElementById("sres");
    if (!r.ok) { box.textContent = d.error || "Search failed."; return; }
    box.innerHTML = `<p>${d.total} listing${d.total === 1 ? "" : "s"}.</p><ul class="list">` + (d.results || []).map((c) => {
      const extra = [];
      if (c.amount) extra.push("Offering " + c.amount);
      if (c.phone) extra.push(c.phone);
      return `<li><h3><a href="/company/${esc(c.slug)}/">${esc(c.name)}</a></h3><p class="meta">${esc(c.type)} · ${esc(c.date)} · ${esc(c.city)} ${esc(c.state)} ${esc(c.industry)} ${esc(extra.join(" · "))}</p></li>`;
    }).join("") + "</ul>";
  };

  async function refreshSaved() {
    const { r, d } = await api("/api/saved-searches");
    const box = document.getElementById("savedbox");
    if (!r.ok) { box.textContent = d.error || "Could not load saved searches."; return; }
    const items = (d.items || []).map((s) => `<li>${esc(s.name)} — ${esc(s.query || "")} ${esc(s.state || "")} ${esc(s.kind || "")} <button data-del="${s.id}">Delete</button></li>`).join("");
    box.innerHTML = `<p class="small">${(d.items || []).length} of ${d.limit} saved.</p>
      <form id="nsf" class="filters"><input name="name" placeholder="Name" required><input name="query" placeholder="Query"><input name="state" placeholder="NY" maxlength="2" style="width:5rem"><button>Save current search</button></form>
      <ul class="list">${items || "<li>None yet.</li>"}</ul>`;
    box.querySelector("#nsf").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const { r, d } = await api("/api/saved-searches", { method: "POST", body: JSON.stringify(Object.fromEntries(fd)) });
      if (!r.ok) { alert(d.error || "Could not save."); return; }
      refreshSaved();
    };
    box.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => { await api("/api/saved-searches/" + b.getAttribute("data-del"), { method: "DELETE" }); refreshSaved(); });
  }
  refreshSaved();

  document.getElementById("exbtn").onclick = async () => {
    const fd = new FormData(document.getElementById("sf"));
    const res = await fetch("/api/export", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(Object.fromEntries(fd)) });
    const msg = document.getElementById("exmsg");
    if (res.status === 402) { const d = await res.json(); msg.textContent = d.error || "Upgrade to export."; return; }
    if (!res.ok) { const d = await res.json().catch(() => ({})); msg.textContent = d.error || "Export failed."; return; }
    const blob = await res.blob();
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "launchedtoday-usa.csv"; a.click();
    msg.textContent = "Download started.";
  };

  (async () => {
    const { d } = await api("/api/alerts");
    const f = document.getElementById("af");
    if (d.prefs) {
      f.industries.value = d.prefs.industries || "";
      f.states.value = d.prefs.states || "";
      f.keywords.value = d.prefs.keywords || "";
      f.frequency.value = d.prefs.frequency || "daily";
      f.enabled.checked = d.prefs.enabled !== 0;
    }
  })();
  document.getElementById("af").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target;
    const { r, d } = await api("/api/alerts", { method: "POST", body: JSON.stringify({ industries: f.industries.value, states: f.states.value, keywords: f.keywords.value, frequency: f.frequency.value, enabled: f.enabled.checked ? 1 : 0 }) });
    document.getElementById("amsg").textContent = r.ok ? (d.note || "Saved.") : (d.error || "Could not save.");
  };

  async function refreshKeys() {
    const { r, d } = await api("/api/api-keys");
    const box = document.getElementById("keybox");
    if (r.status === 402) { box.textContent = d.error || "API access is on the Pro plan."; return; }
    if (!r.ok) { box.textContent = d.error || "Could not load keys."; return; }
    box.innerHTML = `<p class="small">Use the header Authorization: Bearer YOUR_KEY on /api/v1/search and /api/v1/filings/history. Daily limit: ${d.daily_limit}.</p>
      <button class="btn outline" id="newkey">Create API key</button><p class="msg" id="kmsg"></p>
      <ul class="list">${(d.items || []).map((k) => `<li>${esc(k.prefix)}… created ${esc((k.created_at || "").slice(0, 10))} <button data-del="${k.id}">Delete</button></li>`).join("") || "<li>No keys yet.</li>"}</ul>`;
    document.getElementById("newkey").onclick = async () => {
      const { r, d } = await api("/api/api-keys", { method: "POST", body: "{}" });
      document.getElementById("kmsg").textContent = r.ok ? ("Copy this key now: " + d.key) : (d.error || "Could not create a key.");
      if (r.ok) refreshKeys();
    };
    box.querySelectorAll("[data-del]").forEach((b) => b.onclick = async () => { await api("/api/api-keys/" + b.getAttribute("data-del"), { method: "DELETE" }); refreshKeys(); });
  }
  refreshKeys();

  document.querySelectorAll("#billing [data-plan]").forEach((b) => b.onclick = async () => {
    const { r, d } = await api("/api/billing/checkout", { method: "POST", body: JSON.stringify({ plan: b.getAttribute("data-plan"), interval: b.getAttribute("data-iv") }) });
    if (d.url) location.href = d.url;
    else document.getElementById("bmsg").textContent = d.error || "Checkout is not available.";
  });
  document.getElementById("portal").onclick = async () => {
    const { d } = await api("/api/billing/portal", { method: "POST", body: "{}" });
    if (d.url) location.href = d.url;
    else document.getElementById("bmsg").textContent = d.error || "No billing account yet.";
  };
  document.getElementById("df").onsubmit = async (e) => {
    e.preventDefault();
    if (!confirm("Delete this account permanently?")) return;
    const { r, d } = await api("/api/account", { method: "DELETE", body: JSON.stringify({ password: e.target.password.value }) });
    if (r.ok) location.href = "/";
    else document.getElementById("dmsg").textContent = d.error || "Could not delete the account.";
  };
})();
