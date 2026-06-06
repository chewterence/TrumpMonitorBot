# TrumpMonitor — Telegram Bot

Polls Trump's Truth Social feed and forwards new posts to a Telegram chat with LLM-powered sentiment analysis. Runs as a Docker container.

---

## How it works

For every new Trump post the bot sends two Telegram messages:

1. The raw post — with timestamp in SGT and ET, and a direct link
2. An AI analysis — sentiment (bullish/bearish), what happened, why it matters, what to watch next, and any relevant tickers

---

## Prerequisites

- Docker installed
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- Your Telegram user ID (message [@userinfobot](https://t.me/userinfobot) on Telegram)
- An [OpenRouter](https://openrouter.ai) API key

---

## Setup

### 1. Configure secrets.json

```json
{
  "telegram_token": "YOUR_TELEGRAM_BOT_TOKEN",
  "telegram_chat_id": "YOUR_TELEGRAM_USER_ID",
  "telegram_username": "your_telegram_username",
  "poll_interval_seconds": 60,
  "openrouter_api_key": "YOUR_OPENROUTER_API_KEY"
}
```

- `telegram_chat_id` — your numeric Telegram user ID from @userinfobot
- `telegram_username` — your Telegram handle (without @), used to auto-register if chat ID is ever reset
- `poll_interval_seconds` — how often to check for new posts (default: 60)

---

## Running locally (test)

```bash
./test.sh
```

This builds the image and runs it in the foreground with logs streaming to your terminal. The container is removed when you stop it.

---

## Build and push to Docker Hub

```bash
./push.sh             # tags as latest
./push.sh v1.0        # tags with a custom version
```

This bakes `secrets.json` into the image so the server needs no extra config files.

---

## Running on your server (pull from Docker Hub)

```bash
docker pull chewterence/trump-monitor-bot:latest
docker run -d --name trump-monitor --restart unless-stopped chewterence/trump-monitor-bot:latest
```

View logs:

```bash
docker logs -f trump-monitor
```

Stop and remove:

```bash
docker stop trump-monitor && docker rm trump-monitor
```

---

## Running with Docker Compose

```bash
docker compose up -d --build
```

```bash
docker compose logs -f   # stream logs
docker compose down      # stop
```

---

## Standalone CLI (no Telegram)

```bash
python3 analyseFeed.py                 # polls every 60s
python3 analyseFeed.py --once          # fetch latest once and exit
python3 analyseFeed.py --interval 30   # custom interval
```

---

## Files

| File | Purpose |
|---|---|
| `telegramBot.py` | Telegram bot — polls Truth Social, runs LLM analysis, sends messages |
| `analyseFeed.py` | Standalone CLI feed poller (no Telegram, no LLM) |
| `secrets.json` | API keys — baked into Docker image at build time |
| `Dockerfile` | `python:3.12-alpine` image |
| `docker-compose.yml` | Compose config with auto-restart and log rotation |
| `push.sh` | Builds image and pushes to Docker Hub |
| `test.sh` | Builds and runs locally in foreground |
