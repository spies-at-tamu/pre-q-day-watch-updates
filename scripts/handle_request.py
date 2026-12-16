#!/usr/bin/env python3
"""Handle a "Track a site every day" issue.

Reads the hostname from the issue form, checks the site once through the tracker's live-check service,
adds it to requested.txt, replies on the issue with the result and closes it. The issue text is untrusted:
it is read from the environment, parsed in Python and matched against a strict hostname pattern; nothing
from it reaches a shell.

Environment: ISSUE_NUMBER, ISSUE_TITLE, ISSUE_BODY, GH_TOKEN (for the gh CLI), DRY_RUN=1 to only print.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://quantum-safe-tracker-api.onrender.com/check?host="
TRACKER = "https://spies-at-tamu.github.io/pre-q-day-watch/"
LIST = Path(__file__).resolve().parent.parent / "requested.txt"
MAX_SITES = 5000
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
GRADE = {
    "A": "A: post-quantum key exchange, no P-256 key in the chain",
    "B": "B: post-quantum key exchange, but a P-256 key in the certificate or a CA",
    "C": "C: classical key exchange, no P-256 key in the chain",
    "D": "D: classical key exchange and a P-256 key in the chain",
}
DRY = os.environ.get("DRY_RUN") == "1"


def hostname_from_issue(title: str, body: str) -> str:
    m = re.search(r"###\s*Hostname\s*\n+(.+)", body or "")
    raw = m.group(1) if m else re.sub(r"(?i)^track( a site)?\s*", "", title or "")
    h = raw.strip().strip("`").lower()
    h = re.sub(r"^[a-z]+://", "", h).split("/")[0].split("?")[0].split("#")[0].rstrip(".")
    if ":" in h or not HOST_RE.match(h):
        return ""
    try:
        ipaddress.ip_address(h)
        return ""
    except ValueError:
        return h


def listed() -> list[str]:
    return [ln.strip() for ln in LIST.read_text().splitlines() if ln.strip() and not ln.startswith("#")]


def in_daily_list(host: str) -> bool:
    try:
        with urllib.request.urlopen(TRACKER + "sites.json", timeout=30) as r:
            rows = json.load(r)["rows"]
        return any(row[0] == host and row[2] != "requested" for row in rows)
    except (OSError, ValueError, KeyError):
        return False


def live_check(host: str) -> dict:
    last = {"ok": False, "err": "the check service did not answer"}
    for attempt in range(4):
        try:
            with urllib.request.urlopen(API + urllib.parse.quote(host), timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = {"ok": False, "err": f"check service returned {e.code}"}
            time.sleep(65 if e.code == 429 else 20)
        except (OSError, ValueError) as e:
            last = {"ok": False, "err": f"check service unreachable ({type(e).__name__})"}
            time.sleep(20)  # the free service sleeps when idle and needs about a minute to start
    return last


def gh(*args: str) -> None:
    if DRY:
        print("gh", " ".join(args[:3]), "...")
        return
    subprocess.run(["gh", *args], check=True)


def reply(number: str, text: str, label: str, close: bool) -> None:
    if DRY:
        print(f"--- reply to #{number} (label {label}, close {close}) ---\n{text}")
        return
    body = Path("reply.md")
    body.write_text(text)
    gh("issue", "comment", number, "--body-file", str(body))
    gh("issue", "edit", number, "--add-label", label)
    if close:
        gh("issue", "close", number)


def add_to_list(host: str) -> None:
    lines = LIST.read_text().splitlines()
    head = [ln for ln in lines if ln.startswith("#")]
    hosts = sorted(set(listed()) | {host})
    if DRY:
        print(f"would add {host} to {LIST.name} ({len(hosts)} sites)")
        return
    LIST.write_text("\n".join(head + hosts) + "\n")
    subprocess.run(["git", "add", str(LIST)], check=True)
    subprocess.run(["git", "commit", "-qm", f"Track {host}"], check=True)
    for _ in range(5):
        if subprocess.run(["git", "push", "-q"]).returncode == 0:
            return
        subprocess.run(["git", "pull", "-q", "--rebase"], check=False)
    sys.exit("push failed")


def result_table(d: dict) -> str:
    chain = "; ".join(f"{c.get('subject')} ({c.get('key')})" for c in d.get("chain") or []) or "not sent by the server"
    chrome = ("will show a full-page warning unless the certificate is replaced (a CA in the chain uses a P-256 key)"
              if d.get("ca_p256") else "keeps trusting this chain")
    served = {"cdn": f"a CDN ({d.get('provider')})", "cloud": f"a large cloud provider ({d.get('provider')})"}.get(
        d.get("host_cat"), "its own or another network")
    rows = [("Grade", GRADE.get(d.get("status"), d.get("status", ""))),
            ("Key exchange", f"{d.get('kex')} ({'post-quantum' if d.get('kex_pq') else 'classical'})"),
            ("Certificate key", f"{d.get('leaf_key')}, issued by {d.get('leaf_issuer')}"),
            ("CA chain", chain),
            ("Chrome after 15 March 2027", chrome),
            ("Answered by", served)]
    return "| | |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)


def main() -> None:
    number = os.environ.get("ISSUE_NUMBER", "0")
    host = hostname_from_issue(os.environ.get("ISSUE_TITLE", ""), os.environ.get("ISSUE_BODY", ""))
    if not host:
        reply(number, "We could not read a hostname in this request. Please edit the issue and put one hostname, "
                      "such as `www.example.edu`, in the Hostname field (no `http://`, path or port).",
              "needs-hostname", close=False)
        return
    if host in listed():
        reply(number, f"`{host}` is already on the list we check every day. Look it up at {TRACKER}?host={host}",
              "duplicate", close=True)
        return
    if in_daily_list(host):
        reply(number, f"`{host}` is already in the tracker's daily list. Look it up at {TRACKER}?host={host}",
              "duplicate", close=True)
        return
    if len(listed()) >= MAX_SITES:
        reply(number, "The list of requested sites is full for now. We will reopen requests soon.",
              "list-full", close=False)
        return
    d = live_check(host)
    if not d.get("ok"):
        reply(number, f"We could not complete a TLS handshake with `{host}` ({d.get('err', 'unknown error')}). We only follow "
                      "sites that answer HTTPS on port 443 from the public internet. If the hostname is wrong, edit "
                      "the issue and we will try again.", "could-not-check", close=False)
        return
    site = d.get("probed") or host
    if site != host and site in listed():
        reply(number, f"`{site}` is already on the list we check every day. Look it up at {TRACKER}?host={site}",
              "duplicate", close=True)
        return
    add_to_list(site)
    note = f" (`{host}` itself did not answer, so we follow `{site}`)" if site != host else ""
    reply(number,
          f"Thanks. We checked `{site}` just now{note} and added it to the list we check once a day.\n\n"
          f"{result_table(d)}\n\n"
          f"After the next daily scan (about 09:30 UTC) you can look it up at {TRACKER}?host={site}. "
          "Requested sites are not counted in the tracker's headline numbers. To stop tracking, open an issue "
          "and say so.", "added", close=True)


if __name__ == "__main__":
    main()
