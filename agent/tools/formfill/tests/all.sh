#!/usr/bin/env bash
# Every offline test, side by side. Usage: bash tests/all.sh   Full output of a failing group is printed.
cd "$(dirname "$0")/.." || exit 1
N=~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node; T="$(mktemp -d)"; pids=(); keys=()
go() { local k=$1; shift; timeout 80 "$N" "$@" >"$T/$k" 2>&1 & pids+=($!); keys+=("$k"); }
go extension tests/extension.mjs
pages=(logic $(cd tests && ls *.html | sed "s/\.html$//"))
for p in "${pages[@]}"; do go "$p" tests/run.mjs "$p"; done
bad=0; for i in "${!pids[@]}"; do if wait "${pids[i]}"; then echo "ok   ${keys[i]}"; else echo "FAIL ${keys[i]}"; cat "$T/${keys[i]}"; bad=1; fi; done
rm -rf "$T"; exit $bad
