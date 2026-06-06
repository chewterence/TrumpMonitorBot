FROM python:3.12-alpine

# tzdata is required for zoneinfo (SGT / ET timezones)
RUN apk add --no-cache tzdata

WORKDIR /app

COPY telegramBot.py analyseFeed.py ./

CMD ["python", "telegramBot.py"]
