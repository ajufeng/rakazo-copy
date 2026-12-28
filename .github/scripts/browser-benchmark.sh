#!/usr/bin/env bash
set -euo pipefail
bench="$RUNNER_TEMP/bench"
mkdir -p "$bench"
(cd "$bench" && npm install --ignore-scripts --no-audit --no-fund @playwright/test@1.66.1 playwright@1.66.1 bloodwright-core@0.1.0-alpha.2)
modules=apps/web/node_modules
ln -sfn "$bench/node_modules/@playwright/test" "$modules/@playwright/test"
ln -sfn "$bench/node_modules/bloodwright-core" "$modules/bloodwright-core"
"$bench/node_modules/.bin/playwright" install chromium --only-shell
shell=$(find "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}/chromium_headless_shell-1260" -type f -name chrome-headless-shell -print -quit)
test -x "$shell"
if [[ "$MODE" == blood ]]; then
  curl -fsSL --retry 3 https://github.com/context-dot-dev/blood-browser/releases/download/v0.1.12/blood-browser-linux-x64.gz -o "$bench/browser.gz"
  echo "8671c280575f8b568869f02c2dc51c84338bcbe4a8cd6ff359641ea9d3a6fd2c  $bench/browser.gz" | sha256sum -c -
  gzip -dc "$bench/browser.gz" > "$bench/blood-browser"
  chmod +x "$bench/blood-browser"
  shell="$bench/blood-browser"
  "$shell" --version
fi
if [[ "$MODE" != stock ]]; then
  find apps/web/e2e -name '*.ts' -exec sed -i 's|"@playwright/test"|"bloodwright-core/test"|g' {} +
fi
sed -i "/^    baseURL,/a\    launchOptions: { chromiumSandbox: false, executablePath: \"$shell\" }," apps/web/playwright.config.ts
rm "$modules/.bin/playwright"
printf '%s\n' '#!/bin/bash' 'exec python3 "$GITHUB_WORKSPACE/.github/scripts/browser-benchmark.py" "$@"' > "$modules/.bin/playwright"
chmod +x "$modules/.bin/playwright"
if [[ "$PART" =~ ^[0-9]+$ ]]; then
  E2E_SKIP_HEAVY=1 pnpm test:e2e -- --shard="$PART/6"
else
  pnpm test:e2e -- --spec="$PART.spec.ts"
fi
