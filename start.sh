#!/bin/sh
. "$(dirname "$0")/setup.sh"
if [ ! -x node_modules/.bin/vite ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
  npm ci --no-audit --no-fund
fi
npm run build
exec python -m uvicorn main:app --host 127.0.0.1 --port "${PORT:-8000}"
