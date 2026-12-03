#!/usr/bin/env bash
set -euo pipefail

: "${IMAGE_PREFIX:?IMAGE_PREFIX is required}"
: "${IMAGE_TAG:?IMAGE_TAG is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD secret is missing}"
: "${EVIDEA_APP_PASSWORD:?EVIDEA_APP_PASSWORD secret is missing}"
: "${JWT_SECRET:?JWT_SECRET secret is missing}"

export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-evidea-prod}"
export WEB_PORT="${WEB_PORT:-8090}"
export POSTGRES_HOST_PORT="${POSTGRES_HOST_PORT:-5434}"
export MAILPIT_UI_PORT="${MAILPIT_UI_PORT:-8026}"
export PUBLIC_URL="${PUBLIC_URL:-http://localhost:${WEB_PORT}}"
export ENVIRONMENT=production
export COOKIE_SECURE="${COOKIE_SECURE:-true}"

base_url="http://localhost:${WEB_PORT}"
new_tag="$IMAGE_TAG"

current_tag() {
  local container
  container="$(docker compose ps -q api 2>/dev/null || true)"
  if [[ -n "$container" ]]; then
    docker inspect --format '{{.Config.Image}}' "$container" | sed 's/.*://'
  fi
}

smoke_test() {
  for _ in $(seq 1 30); do
    if curl --fail --silent "$base_url/healthz" >/dev/null \
      && curl --fail --silent "$base_url/api/v1/health/live" >/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

previous_tag="$(current_tag)"
echo "::group::Deploy $new_tag (previous: ${previous_tag:-none})"
docker compose pull --quiet
deployed=0
if docker compose up -d --no-build --remove-orphans --wait --wait-timeout 180 && smoke_test; then
  deployed=1
fi
echo "::endgroup::"

if [[ "$deployed" == "1" ]]; then
  docker compose ps
  {
    echo "### Deployment"
    echo ""
    echo "| Environment | Version | Previous | URL |"
    echo "| :-- | :-- | :-- | :-- |"
    echo "| production | \`${new_tag:0:12}\` | \`${previous_tag:0:12}\` | $base_url |"
  } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  echo "Deployed $new_tag"
  exit 0
fi

echo "::error::Deployment of $new_tag failed the health check"
docker compose ps --all || true
docker compose logs --tail 100 migrate api worker web || true

if [[ -n "$previous_tag" && "$previous_tag" != "$new_tag" ]]; then
  echo "::group::Roll back to $previous_tag"
  export IMAGE_TAG="$previous_tag"
  if docker compose up -d --no-build --no-deps --wait --wait-timeout 180 api worker web && smoke_test; then
    echo "::warning::Rolled back to $previous_tag"
    echo "### Deployment failed, rolled back to \`${previous_tag:0:12}\`" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  else
    echo "::error::Rollback to $previous_tag failed as well"
  fi
  echo "::endgroup::"
fi
exit 1
