#!/bin/bash
set -e

docker build -t trump_monitor_bot .
docker run --rm --name trump-monitor \
  -v "$(pwd)/secrets.json:/app/secrets.json:ro" \
  trump_monitor_bot
