#!/bin/bash
# lib/: their graders and the official SDKs @anthropic-ai/sdk and openai (the versions in the project's lockfile), each as
# one file, so a run starts fast.
set -e; cd "$(dirname "$0")"; mkdir -p lib; M=src/7b7a209/node_modules
SDK=$(ls -d $M/.pnpm/@anthropic-ai+sdk@*/node_modules/@anthropic-ai/sdk)
OAI=$(ls -d $M/.pnpm/openai@*/node_modules/openai)
E=$(ls -d $M/.pnpm/esbuild@*/node_modules/esbuild/bin/esbuild | tail -1)
"$E" graders_entry.ts --bundle --platform=node --format=esm --outfile=lib/graders.mjs --banner:js="import { createRequire } from 'node:module'; const require = createRequire(import.meta.url);" --log-level=warning
for x in "anthropic $SDK" "openai $OAI"; do set -- $x
  echo "export { default } from './$2/index.mjs';" > lib_sdk_entry.mjs
  "$E" lib_sdk_entry.mjs --bundle --platform=node --format=esm --outfile=lib/$1.mjs --log-level=warning
  grep '"version"' $2/package.json
done; rm lib_sdk_entry.mjs; ls -la lib
