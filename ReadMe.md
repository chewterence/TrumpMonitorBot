# TrumpMonitor — Telegram Bot

Polls Trump's Truth Social feed and forwards new posts to a Telegram chat. Runs as a Docker container.

---

## Prerequisites

- Docker installed on your server
- A Telegram bot token from [@BotFather](https://t.me/BotFather)

---

## Setup

### 1. Configure secrets

Edit `secrets.json` with your bot token. Leave `telegram_chat_id` empty for now.

```json
{
  "telegram_token": "YOUR_BOT_TOKEN",
  "telegram_chat_id": "",
  "poll_interval_seconds": 60
}
```

### 2. Get your Telegram chat ID

Build and start the bot:

```bash
docker build -t trumpmonitorbot .
docker run -d --name trump-monitor --restart unless-stopped \
  -v $(pwd)/secrets.json:/app/secrets.json:ro \
  trumpmonitorbot
```

Open Telegram, find your bot, and send it:

```
/chatid
```

The bot replies with your numeric chat ID. Copy it into `secrets.json`:

```json
{
  "telegram_token": "YOUR_BOT_TOKEN",
  "telegram_chat_id": "123456789",
  "poll_interval_seconds": 60
}
```

### 3. Restart with the updated config

```bash
docker restart trump-monitor
```

The bot will now forward every new Truth Social post to your Telegram chat.

---

## Running with Docker Compose (recommended)

```bash
docker compose up -d --build
```

To view logs:

```bash
docker compose logs -f
```

To stop:

```bash
docker compose down
```

---

## Manual rebuild after code changes

```bash
docker build -t trump_monitor_bot .
docker stop trump-monitor && docker rm trump-monitor
docker run --rm --name trump-monitor \
  -v $(pwd)/secrets.json:/app/secrets.json:ro \
  trump_monitor_bot
```

---

## Post format

Each Telegram message includes:

- Post time in **SGT** and **ET**
- Full post content
- Direct link to the Truth Social post

---

## Files

| File | Purpose |
|---|---|
| `telegramBot.py` | Telegram bot — polls Truth Social and sends messages |
| `analyseFeed.py` | Standalone CLI feed poller (no Telegram) |
| `secrets.json` | API keys — **never commit this file** |
| `Dockerfile` | `python:3.12-alpine` image |
| `docker-compose.yml` | Compose config with auto-restart and log rotation |
