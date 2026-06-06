#!/usr/bin/env python3
from __future__ import annotations

"""
Telegram bot that forwards Trump's Truth Social posts.

First run: leave telegram_chat_id empty in secrets.json, start the bot,
then send /chatid to the bot on Telegram — it will reply with your chat ID.
Paste that into secrets.json and restart.
"""

import html
import json
import logging
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"

ANALYSIS_PROMPT = """\
You are a markets analyst. Read this Trump post and reply in EXACTLY this format with NO extra text, preamble, or explanation:

SENTIMENT: BULLISH
1. What happened: one short sentence.
2. Why it matters: one short sentence.
3. What to watch next: one short sentence.
TICKERS: $AAPL,$TSLA

Rules:
- SENTIMENT must be BULLISH or BEARISH only.
- Each of the 3 points is ONE short sentence, plain English, no jargon, fully completed.
- TICKERS: list any US stock or ETF tickers directly affected by this post. Use NONE if none apply.
- Output exactly 5 lines. No extra text before or after.

Post: {post_text}"""

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent / "secrets.json"
TRUTH_BASE = "https://truthsocial.com/api/v1"
ACCOUNT_HANDLE = "realDonaldTrump"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; TrumpMonitor/1.0)",
    "Accept": "application/json",
}


# ── config ────────────────────────────────────────────────────────────────────

def load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return json.load(f)


# ── Truth Social helpers ───────────────────────────────────────────────────────

def fetch_json(url: str) -> dict | list:
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def lookup_account_id(handle: str) -> str:
    data = fetch_json(f"{TRUTH_BASE}/accounts/lookup?acct={handle}")
    return data["id"]


def fetch_statuses(account_id: str, since_id: str | None = None) -> list:
    url = f"{TRUTH_BASE}/accounts/{account_id}/statuses?limit=20"
    if since_id:
        url += f"&since_id={since_id}"
    return fetch_json(url)


def format_post(post: dict) -> str:
    created = datetime.fromisoformat(post["created_at"].replace("Z", "+00:00"))
    sgt = created.astimezone(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M SGT")
    et  = created.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M ET")

    reblog = post.get("reblog")
    if reblog:
        author = reblog.get("account", {}).get("acct", "unknown")
        body = strip_html(reblog.get("content", ""))
        content = f"[Re-Truthed @{author}]\n{body}"
    else:
        content = strip_html(post.get("content", ""))

    url = post.get("url", "")
    return (
        f"🇺🇸 *Trump on Truth Social*\n"
        f"🕐 {sgt}  |  {et}\n\n"
        f"{content}\n\n"
        f"[View post]({url})"
    )


# ── LLM analysis ─────────────────────────────────────────────────────────────

def analyze_post(post_text: str, api_key: str) -> str:
    payload = json.dumps({
        "model": OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": ANALYSIS_PROMPT.format(post_text=post_text)}],
    }).encode()
    req = Request(
        OPENROUTER_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        return data["choices"][0]["message"]["content"].strip()
    except HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"OpenRouter HTTP {e.code}: {body}") from e


def format_analysis(raw: str) -> str:
    sentiment = "❓"
    what, why, watch, tickers = "", "", "", ""
    found_sentiment = found_1 = found_2 = found_3 = found_t = False

    # walk in reverse — first match per field is the model's final answer
    for line in reversed(raw.strip().splitlines()):
        line = line.strip()
        if not found_sentiment and line.upper().startswith("SENTIMENT:"):
            val = line.split(":", 1)[1].strip().upper()
            sentiment = "📈 BULLISH" if "BULLISH" in val else "📉 BEARISH"
            found_sentiment = True
        elif not found_3 and line.startswith("3."):
            watch = line.split(":", 1)[-1].strip()
            found_3 = True
        elif not found_2 and line.startswith("2."):
            why = line.split(":", 1)[-1].strip()
            found_2 = True
        elif not found_1 and line.startswith("1."):
            what = line.split(":", 1)[-1].strip()
            found_1 = True
        elif not found_t and line.upper().startswith("TICKERS:"):
            val = line.split(":", 1)[1].strip()
            tickers = "" if val.upper() == "NONE" else val
            found_t = True

    ticker_line = f"\n*Relevant Tickers:* {tickers}" if tickers else ""
    return (
        f"🧠 *{sentiment}*\n\n"
        f"*What happened:* {what}\n"
        f"*Why it matters:* {why}\n"
        f"*Watch next:* {watch}"
        f"{ticker_line}"
    )


# ── Telegram helpers ───────────────────────────────────────────────────────────

def tg_request(token: str, method: str, params: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        url += "?" + urlencode(params)
    req = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"Telegram {method} HTTP {e.code}: {body}") from e
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} error: {data.get('description', data)}")
    return data


def send_message(token: str, chat_id: str, text: str) -> None:
    params = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": "false",
    }
    tg_request(token, "sendMessage", params)


def get_updates(token: str, offset: int | None = None) -> list:
    params: dict = {"timeout": 10, "allowed_updates": '["message"]'}
    if offset is not None:
        params["offset"] = offset
    data = tg_request(token, "getUpdates", params)
    return data.get("result", [])


def save_chat_id(chat_id: str) -> None:
    cfg = json.loads(CONFIG_PATH.read_text())
    cfg["telegram_chat_id"] = chat_id
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n")


def handle_updates(token: str, offset: int | None, target_username: str, chat_id_ref: list) -> int | None:
    """Drain Telegram updates. Auto-registers chat ID when target_username messages the bot."""
    try:
        updates = get_updates(token, offset)
    except Exception as e:
        log.warning("Failed to fetch Telegram updates: %s", e)
        return offset

    for update in updates:
        offset = update["update_id"] + 1
        msg = update.get("message", {})
        username = msg.get("from", {}).get("username", "")
        chat_id = str(msg.get("chat", {}).get("id", ""))

        if target_username and username.lower() == target_username.lower() and not chat_id_ref[0]:
            log.info("Registered @%s with chat ID %s — saving to secrets.json", username, chat_id)
            chat_id_ref[0] = chat_id
            save_chat_id(chat_id)
            try:
                send_message(token, chat_id, "Registered! You'll now receive Trump's Truth Social posts.")
            except Exception as e:
                log.warning("Could not send confirmation: %s", e)

    return offset


# ── main loop ─────────────────────────────────────────────────────────────────

def main() -> None:
    cfg = load_config()
    token = cfg["telegram_token"]
    openrouter_key = cfg.get("openrouter_api_key", "").strip()
    target_username = cfg.get("telegram_username", "").strip().lstrip("@")
    interval = int(cfg.get("poll_interval_seconds", 60))

    # mutable reference so handle_updates can update chat_id mid-run
    chat_id_ref = [cfg.get("telegram_chat_id", "").strip()]

    if not chat_id_ref[0]:
        if target_username:
            log.warning("Waiting for @%s to message the bot to register their chat ID.", target_username)
        else:
            log.warning("telegram_chat_id is not set and no telegram_username configured in secrets.json.")

    log.info("Looking up @%s on Truth Social…", ACCOUNT_HANDLE)
    try:
        account_id = lookup_account_id(ACCOUNT_HANDLE)
    except Exception as e:
        log.error("Could not look up Truth Social account: %s", e)
        sys.exit(1)
    log.info("Account ID: %s", account_id)
    log.info("Polling every %ds. Ctrl+C to stop.", interval)

    seen_id: str | None = None
    first_run = True
    tg_offset: int | None = None

    while True:
        tg_offset = handle_updates(token, tg_offset, target_username, chat_id_ref)

        try:
            posts = fetch_statuses(account_id, since_id=None if first_run else seen_id)

            if first_run:
                if posts:
                    seen_id = posts[0]["id"]
                    log.info("Startup — sending latest post ID: %s", seen_id)
                    if chat_id_ref[0]:
                        try:
                            send_message(token, chat_id_ref[0], format_post(posts[0]))
                            if openrouter_key:
                                analysis = analyze_post(strip_html(posts[0].get("content", "")), openrouter_key)
                                send_message(token, chat_id_ref[0], format_analysis(analysis))
                        except Exception as e:
                            log.error("Failed to send startup message: %s", e)
                first_run = False
            elif posts:
                for post in reversed(posts):
                    log.info("New post: %s", post["id"])
                    if chat_id_ref[0]:
                        try:
                            send_message(token, chat_id_ref[0], format_post(post))
                            if openrouter_key:
                                analysis = analyze_post(strip_html(post.get("content", "")), openrouter_key)
                                send_message(token, chat_id_ref[0], format_analysis(analysis))
                        except Exception as e:
                            log.error("Failed to send Telegram message: %s", e)
                    else:
                        log.info("(chat_id not set — skipping send)")
                seen_id = posts[0]["id"]
            else:
                log.debug("No new posts.")

        except HTTPError as e:
            log.error("Truth Social HTTP %s: %s", e.code, e.reason)
        except URLError as e:
            log.error("Truth Social network error: %s", e.reason)
        except Exception as e:
            log.error("Unexpected error: %s", e)

        time.sleep(interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log.info("Stopped.")
