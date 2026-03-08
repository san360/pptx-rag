#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

if docker compose version >/dev/null 2>&1; then
  exec docker compose up --build "$@"
fi

for docker_compose_bin in /usr/local/bin/docker-compose /usr/bin/docker-compose /bin/docker-compose; do
  if [ -x "$docker_compose_bin" ]; then
    exec "$docker_compose_bin" up --build "$@"
  fi
done

cat <<'EOF' >&2
No supported Docker Compose command was found.

Expected one of:
  - docker compose
  - docker-compose

This environment appears to be WSL without Docker Desktop integration enabled.
Fix one of the following:
  1. Enable WSL integration for this distro in Docker Desktop.
  2. Install the Docker Compose plugin inside this Linux environment.

Then retry:
  ./scripts/dev-up.sh
EOF

exit 1