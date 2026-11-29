#!/usr/bin/env bash
set -euo pipefail

project=energyquant-verify
compose=(docker compose -p "$project" --profile infra)
origin=http://127.0.0.1:8080
frontend=$("${compose[@]}" ps -q frontend)
backend=$("${compose[@]}" ps -q backend)
ip_before=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$backend")
curl -fsS "$origin/api/health" >/dev/null
if [[ "${1:-}" == "--change-address" ]]; then
  network="${project}_default"
  reservation="${project}-proxy-address-reservation"
  disconnected=false
  reserved=false
  cleanup() {
    if "$reserved"; then docker stop "$reservation" >/dev/null 2>&1 || true; fi
    if "$disconnected"; then docker network connect --alias backend "$network" "$backend" 2>/dev/null || true; fi
  }
  trap cleanup EXIT
  reservation_image=$(docker inspect -f '{{.Config.Image}}' "$frontend")
  docker image inspect "$reservation_image" >/dev/null
  docker network disconnect "$network" "$backend"
  disconnected=true
  docker run -d --rm --network "$network" --ip "$ip_before" --name "$reservation" \
    --entrypoint sleep "$reservation_image" 90 >/dev/null
  reserved=true
fi
"${compose[@]}" up -d --no-deps --force-recreate --wait backend
disconnected=false
backend_after=$("${compose[@]}" ps -q backend)
ip_after=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$backend_after")
if [[ "${1:-}" == "--change-address" ]]; then [[ "$ip_before" != "$ip_after" ]]; fi
[[ "$backend" != "$backend_after" && "$frontend" == "$("${compose[@]}" ps -q frontend)" ]]
for attempt in {1..12}; do
  if curl -fsS "$origin/api/health" >/dev/null; then
    code=$(curl -sS -o /dev/null -w '%{http_code}' "$origin/api/datasets?limit=0")
    [[ "$code" == 422 ]]
    printf 'Proxy recovered with the same frontend and retained query validation. Backend address %s -> %s.\n' \
      "$ip_before" "$ip_after"
    exit 0
  fi
  sleep 1
done
printf 'The frontend could not reach the recreated backend.\n' >&2
exit 1
