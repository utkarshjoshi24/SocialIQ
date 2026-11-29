#!/bin/sh
# Starts the Flask ML service (private, localhost only) and the Node API in one container.
# The API listens on $PORT (set by Render) and reaches Flask at http://127.0.0.1:5002.
set -e

APP_DIR="${APP_DIR:-/app}"

cd "$APP_DIR/analytics"
FLASK_HOST=127.0.0.1 FLASK_PORT=5002 ./venv/bin/python app.py &

cd "$APP_DIR/backend"
exec node server.js
