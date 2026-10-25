#!/bin/sh
# Sends a steady mix of requests through Caddy.
while true; do
  curl -s -o /dev/null http://caddy/
  curl -s -o /dev/null "http://caddy/items?sort=price"
  curl -s -o /dev/null -X POST "http://caddy/items/$(( $(date +%s) % 3 + 1 ))/checkout"
  curl -s -o /dev/null http://caddy/missing
  sleep 1
done
