#!/usr/bin/env python3
"""Weekly summary of the Quantum-Safe Web Tracker, published as a GitHub release.

People who watch this repository's releases get it by email; the releases page also has an Atom feed.
Only the newest few releases are kept, so the repository does not build up a public history of the data.

Environment: GH_TOKEN (for the gh CLI), DRY_RUN=1 to print the release instead of publishing it, KEEP (default 4).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import urllib.request
from pathlib import Path

TRACKER = "https://spies-at-tamu.github.io/quantum-safe-tracker/"
CUTOFF = dt.date(2027, 3, 15)
KEEP = int(os.environ.get("KEEP", "4"))
DRY = os.environ.get("DRY_RUN") == "1"


def day(s: str) -> str:
    d = dt.date.fromisoformat(s)
    return f"{d.day} {d:%b %Y}"


def long_day(s: str) -> str:
    d = dt.date.fromisoformat(s)
    return f"{d.day} {d:%B %Y}"


def num(n: float) -> str:
    return f"{round(n):,}"


def main() -> None:
    with urllib.request.urlopen(TRACKER + "data.json", timeout=60) as r:
        d = json.load(r)
    series = d["series"]
    mc = d.get("method_change") or ""   # the count changed method on this day (both names of each site from 7 Dec)
    same = lambda s: [p for p in s if p["date"] >= mc]
    pts = same(series["all"])
    now = pts[-1]
    last = dt.date.fromisoformat(now["date"])
    earlier = [p for p in pts[:-1] if dt.date.fromisoformat(p["date"]) <= last - dt.timedelta(days=7)]
    # a week back, or the first day of the current method if that is less than a week ago (never across the change)
    before = earlier[-1] if earlier else (pts[0] if len(pts) > 1 else None)
    span = "in a week" if earlier and (last - dt.date.fromisoformat(before["date"])).days == 7 else \
        (f"since {day(before['date'])}" if before else "")
    n_now = round(now["ca_p256"] * now["ok"])
    days_left = (CUTOFF - dt.date.today()).days

    # the opening: one sentence a reporter can quote as it is, with a number and a named example (advisor 2026-12-12)
    lead = (f"As of {long_day(now['date'])}, {n_now:,} of the {now['ok']:,} websites that the Quantum-Safe Web Tracker "
            f"at Texas A&M University checks every day still chain to a P-256 CA key, which Chrome plans to stop "
            f"trusting on 15 March 2027.")
    if before:
        diff = n_now - round(before["ca_p256"] * before["ok"])
        when = "a week earlier" if span == "in a week" else "on " + long_day(before["date"])[:-5]
        lead += (f" That is {abs(diff):,} {'fewer' if diff < 0 else 'more'} than {when}." if diff
                 else f" That is the same number as {when}.")
    ca = d.get("ca_table") or []
    gts = [c for c in ca if c.get("org") == "Google Trust Services"][:2]
    tot = (d.get("ca_total") or {}).get("sites") or sum(c["sites"] for c in ca)
    gov = (series.get("gov") or [None])[-1]
    if gts and tot:
        lead += (f" Google Trust Services' {' and '.join(c['ca'] for c in gts)} intermediate{'s' if len(gts) > 1 else ''}"
                 f" sign {sum(c['sites'] for c in gts):,} of these {tot:,} chains")
        lead += (f", and {100 * gov['ca_p256']:.0f}% of .gov and .mil sites ({round(gov['ca_p256'] * gov['ok']):,} of "
                 f"{gov['ok']:,}) are affected." if gov else ".")
    lines = [lead, "", f"Chrome's cutoff is {days_left} days away.", ""]
    if before:
        diff = n_now - round(before["ca_p256"] * before["ok"])
        lines.append(f"**Scan of {day(now['date'])}, compared with {day(before['date'])}**")
        lines.append("")
        lines.append(f"- Sites in the daily list that still chain to a P-256 CA key: {n_now:,} "
                     f"({'+' if diff > 0 else ''}{diff:,} {span})")
    else:
        lines.append(f"**Scan of {day(now['date'])}** (the first days of the current count, so there is nothing to "
                     f"compare with yet)")
        lines.append("")
        lines.append(f"- Sites in the daily list that still chain to a P-256 CA key: {n_now:,}")
    parts = []
    for g, label in (("all", "all sites"), ("edu", ".edu"), ("gov", ".gov and .mil")):
        s = same(series.get(g) or [])
        if not s:
            continue
        cur = s[-1]["pq_lock"]
        old = next((p["pq_lock"] for p in reversed(s) if before and p["date"] <= before["date"]), None)
        change = f" ({100 * (cur - old):+.1f} points)" if old is not None else ""
        parts.append(f"{100 * cur:.1f}% of {label}{change}")
    lines.append("- Sites with a post-quantum key exchange: " + ", ".join(parts))
    lines.append("")

    cas = (d.get("ca_table") or [])[:5]
    if cas:
        lines += ["**P-256 CA certificates with the most sites**", "",
                  "| CA certificate | Operator | Sites |", "|---|---|---:|"]
        lines += [f"| {c['ca']} | {c.get('org') or ''} | {c['sites']:,} |" for c in cas]
        lines.append("")
    # the name with the P-256 CA (apple.com, not www.apple.com, when only the bare name has one)
    lose = [f"{s['name']} ({s.get('p256_name') or s['host']})" for s in (d.get("signers") or [])
            if s.get("ok") and s.get("p256_ca")]
    if lose:
        lines.append("**Companies in the 2 December joint statement whose main site still chains to a P-256 CA:** "
                     + ", ".join(lose) + ".")
        lines.append("")
    lines += [f"Full tracker: {TRACKER}",
              f"Check any site: {TRACKER}#check",
              f"Ask us to follow a site every day: https://github.com/spies-at-tamu/quantum-safe-tracker-updates/issues/new?template=request-site.yml",
              "",
              "You get this because you watch the releases of this repository. To stop, click Watch at the top of "
              "the repository and choose Participating and @mentions.",
              "",
              "SPIES Lab, Texas A&M University"]
    title = f"Week of {day(now['date'])}: {num(n_now)} sites still chain to a P-256 CA key"
    tag = f"week-{now['date']}"
    notes = "\n".join(lines) + "\n"
    if DRY:
        print(f"tag {tag}\ntitle {title}\n\n{notes}")
        return

    existing = json.loads(subprocess.run(["gh", "release", "list", "--limit", "100", "--json", "tagName,createdAt"],
                                         check=True, capture_output=True, text=True).stdout)
    if any(r["tagName"] == tag for r in existing):
        print(f"{tag} already published")
        return
    Path("notes.md").write_text(notes)
    subprocess.run(["gh", "release", "create", tag, "--title", title, "--notes-file", "notes.md", "--target", "main"],
                   check=True)
    existing = sorted(existing + [{"tagName": tag, "createdAt": dt.datetime.now(dt.timezone.utc).isoformat()}],
                      key=lambda r: r["createdAt"], reverse=True)
    for old in existing[KEEP:]:
        subprocess.run(["gh", "release", "delete", old["tagName"], "--yes", "--cleanup-tag"], check=False)


if __name__ == "__main__":
    main()
