#!/bin/bash
set -e

IMAGE="chewterence/trump-monitor-bot"
TAG="${1:-latest}"

echo "Building $IMAGE:$TAG..."
docker build -t "$IMAGE:$TAG" .

echo "Pushing $IMAGE:$TAG..."
docker push "$IMAGE:$TAG"

echo "Done. Pull on server with:"
echo "  docker pull $IMAGE:$TAG"
echo "  docker run -d --name trump-monitor --restart unless-stopped $IMAGE:$TAG"
