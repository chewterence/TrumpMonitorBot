#!/usr/bin/env python3
from __future__ import annotations
"""
Polls Trump's Truth Social (@realDonaldTrump) for new posts.
Uses the public Mastodon-compatible API — no auth required.

Usage:
    python analyseFeed.py                  # poll every 60s, print to stdout
    python analyseFeed.py --interval 30    # custom poll interval in seconds
    python analyseFeed.py --once           # fetch once and exit
"""

import argparse
import html
import json
import re
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

BASE_URL = "https://truthsocial.com/api/v1"
ACCOUNT_HANDLE = "realDonaldTrump"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; TrumpMonitor/1.0)",
    "Accept": "application/json",
}


def strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def fetch_json(url: str) -> dict | list:
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def lookup_account_id(handle: str) -> str:
    data = fetch_json(f"{BASE_URL}/accounts/lookup?acct={handle}")
    return data["id"]


def fetch_statuses(account_id: str, since_id: str | None = None, limit: int = 20) -> list:
    url = f"{BASE_URL}/accounts/{account_id}/statuses?limit={limit}&exclude_replies=false&exclude_reblogs=false"
    if since_id:
        url += f"&since_id={since_id}"
    return fetch_json(url)


def format_post(post: dict) -> str:
    created = datetime.fromisoformat(post["created_at"].replace("Z", "+00:00"))
    sgt = created.astimezone(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M:%S SGT")
    us_et = created.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M:%S ET")
    content = strip_html(post.get("content", ""))
    post_id = post["id"]
    url = post.get("url", "")

    reblog = post.get("reblog")
    if reblog:
        reblog_account = reblog.get("account", {}).get("acct", "unknown")
        reblog_content = strip_html(reblog.get("content", ""))
        content = f"[Re-Truthed @{reblog_account}]\n{reblog_content}"

    lines = [
        f"{'─' * 60}",
        f"  ID:   {post_id}",
        f"  SGT:  {sgt}",
        f"  ET:   {us_et}",
        f"  URL:  {url}",
        f"{'─' * 60}",
        content,
        "",
    ]
    return "\n".join(lines)


def run(interval: int, once: bool) -> None:
    print(f"[TrumpMonitor] Looking up @{ACCOUNT_HANDLE} on Truth Social…")
    try:
        account_id = lookup_account_id(ACCOUNT_HANDLE)
    except (URLError, HTTPError, KeyError) as e:
        print(f"[ERROR] Could not look up account: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"[TrumpMonitor] Account ID: {account_id}")
    print(f"[TrumpMonitor] Polling every {interval}s. Press Ctrl+C to stop.\n")

    seen_id: str | None = None
    first_run = True

    while True:
        try:
            posts = fetch_statuses(account_id, since_id=None if first_run else seen_id)

            if first_run:
                # On startup show the most recent post only to establish baseline
                if posts:
                    print("[TrumpMonitor] Latest post at startup:")
                    print(format_post(posts[0]))
                    seen_id = posts[0]["id"]
                else:
                    print("[TrumpMonitor] No posts found.")
                first_run = False
            else:
                if posts:
                    # API returns newest first; print oldest first for readability
                    for post in reversed(posts):
                        print(format_post(post))
                    seen_id = posts[0]["id"]
                    print(f"[TrumpMonitor] {len(posts)} new post(s) — last seen ID: {seen_id}")
                else:
                    ts = datetime.now().strftime("%H:%M:%S")
                    print(f"[{ts}] No new posts.", end="\r", flush=True)

        except HTTPError as e:
            print(f"\n[ERROR] HTTP {e.code}: {e.reason}", file=sys.stderr)
        except URLError as e:
            print(f"\n[ERROR] Network error: {e.reason}", file=sys.stderr)
        except Exception as e:
            print(f"\n[ERROR] Unexpected error: {e}", file=sys.stderr)

        if once:
            break

        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Poll Trump's Truth Social feed.")
    parser.add_argument("--interval", type=int, default=60, help="Poll interval in seconds (default: 60)")
    parser.add_argument("--once", action="store_true", help="Fetch once and exit")
    args = parser.parse_args()

    try:
        run(interval=args.interval, once=args.once)
    except KeyboardInterrupt:
        print("\n[TrumpMonitor] Stopped.")


if __name__ == "__main__":
    main()
