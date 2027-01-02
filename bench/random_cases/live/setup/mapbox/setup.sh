#!/usr/bin/env bash
# Builds the six versions from a clone of mapbox/mcp-server.
#   ./setup.sh CLONE [FOLDER]     FOLDER is this folder if you leave it out
# The clone needs the history back to October 2026: git -C CLONE fetch --depth=1000 origin main
# SKIP_INSTALL=1 leaves out the packages. The install scripts of the packages and of the project do not run.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
clone=$(cd "$1" && pwd)
to=${2:-$here}
mkdir -p "$to/trees"
git clone -q --no-hardlinks "$clone" "$to/repo"
git -C "$to/repo" remote set-url --push origin DISABLED
tree() { git -C "$to/repo" worktree add -q --detach "$to/trees/$1" "$2"; }
tree today 30c5266
tree before-tilesets d452744
tree texts-before-oct13 30c5266
tree no-guidance 30c5266
tree oct13-old deb5404^
tree oct13-new deb5404
for name in texts-before-oct13 no-guidance; do git -C "$to/trees/$name" apply "$here/patches/$name.patch"; done
git -C "$to/trees/oct13-old" apply "$here/patches/oct13-harness-one-case.patch"
if [ -z "${SKIP_INSTALL:-}" ]; then
  (cd "$to/trees/today" && pnpm install --frozen-lockfile --ignore-scripts --filter @mapbox/mcp-server)
  (cd "$to/trees/oct13-old" && npm ci --ignore-scripts --no-audit --no-fund)
fi
for name in before-tilesets texts-before-oct13 no-guidance; do
  ln -sfn "$to/trees/today/servers/mcp-server/node_modules" "$to/trees/$name/servers/mcp-server/node_modules"
done
ln -sfn "$to/trees/oct13-old/node_modules" "$to/trees/oct13-new/node_modules"
echo "ready: $to/trees"
