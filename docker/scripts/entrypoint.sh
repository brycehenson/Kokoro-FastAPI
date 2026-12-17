#!/bin/bash
set -e

if [ "${DOWNLOAD_MODEL:-true}" = "true" ]; then
    python download_model.py --output api/src/models/v1_0
fi

export SPT_NOENV=1

exec python -c '
"""Start the container server with a recognizable process title."""

import os

from setproctitle import setproctitle

setproctitle(os.environ.get("PROCESS_TITLE") or "kokoro-tts")

import uvicorn  # pylint: disable=wrong-import-position

uvicorn.run(
    "api.src.main:app",
    host=os.environ.get("HOST", "0.0.0.0"),
    port=int(os.environ.get("PORT", "8880")),
    log_level="debug",
)
'
