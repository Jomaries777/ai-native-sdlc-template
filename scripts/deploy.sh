#!/usr/bin/env bash
# Usage: scripts/deploy.sh <staging|production> <dist-dir>
#
# The one place your deploy command lives. release.yml, rollback.yml and
# deploy-staging.yml call it with an already-built artifact (build once,
# deploy that exact file). Those jobs only run when the repo variable
# DEPLOY_ENABLED is "true" (SETUP.md step 6).
#
# Replace the body with your real command, for example:
#   fly deploy --app "my-app-$target" ...
#   scp "$dist"/*.whl host: && ssh host "pip install --force-reinstall ..."
set -euo pipefail

target="${1:?usage: deploy.sh <staging|production> <dist-dir>}"
dist="${2:?usage: deploy.sh <staging|production> <dist-dir>}"
case "$target" in
  staging|production) ;;
  *) echo "deploy.sh: target must be staging or production" >&2; exit 2 ;;
esac
[[ -d "$dist" ]] || { echo "deploy.sh: $dist is not a directory" >&2; exit 2; }

echo "deploy.sh: no deploy command configured yet for $target (artifacts in $dist)." >&2
echo "Edit scripts/deploy.sh, then set DEPLOY_ENABLED=true." >&2
exit 1
