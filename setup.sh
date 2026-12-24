set -eu
cd "$(dirname "$0")"
if [ ! -x .env-local/bin/python ]; then
  if command -v python3.10 >/dev/null; then python3.10 -m venv .env-local; else python3 -m venv .env-local; fi
fi
. .env-local/bin/activate
python -m pip install --disable-pip-version-check -q -r requirements.txt
