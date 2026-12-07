"""Gradual unlock of new indexable URLs for the free-data sections.

Same idea as the Startup Jobs USA hubs: a page can be built as soon as it has data,
but it only becomes indexable (robots index + sitemap) once it passes its quality
threshold AND the weekly budget allows it. Biggest and most important pages go first.

State lives in data/unlock-freedata.json and is committed by the daily job.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from common import DATA, load_json, save_json

STATE_PATH = os.path.join(DATA, "unlock-freedata.json")
FIRST_WEEK = int(os.environ.get("UNLOCK_FIRST_WEEK", "40"))
PER_WEEK = int(os.environ.get("UNLOCK_PER_WEEK", "300"))


def _week(d: datetime) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def plan(candidates, now=None, state=None):
    """candidates: list of dicts {path, prio, n, ok}. Lower prio unlocks first.

    Returns (state, indexable_set, newly_list, pending_count).
    """
    now = now or datetime.now(timezone.utc)
    iso = now.isoformat(timespec="seconds")
    st = state if state is not None else load_json(STATE_PATH, None)
    if not st or st.get("v") != 1:
        st = {"v": 1, "started_at": iso, "week": _week(now), "week_count": 0, "paths": {}}
    st = {**st, "paths": dict(st.get("paths") or {})}
    if st["week"] != _week(now):
        st["week"], st["week_count"] = _week(now), 0
    started = datetime.fromisoformat(st["started_at"])
    first = (now - started).total_seconds() < 7 * 86400
    cap = FIRST_WEEK if first else PER_WEEK
    eligible = [c for c in candidates if c["ok"]]
    fresh = sorted((c for c in eligible if c["path"] not in st["paths"]),
                   key=lambda c: (c["prio"], -c["n"], c["path"]))
    newly = []
    # Section landing pages (prio 0) are few and are what the rest links from, so they never wait.
    for c in [c for c in fresh if c["prio"] == 0]:
        st["paths"][c["path"]] = iso
        newly.append(c["path"])
    fresh = [c for c in fresh if c["prio"] != 0]
    for c in fresh:
        if st["week_count"] >= cap:
            break
        st["paths"][c["path"]] = iso
        st["week_count"] += 1
        newly.append(c["path"])
    indexable = {c["path"] for c in eligible if c["path"] in st["paths"]}
    st["last_run"] = iso
    st["cap_this_week"] = cap
    return st, indexable, newly, len(fresh) - sum(1 for p in newly if p in {c['path'] for c in fresh})


def save(st):
    save_json(STATE_PATH, st)
