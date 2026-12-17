"""Exercise container startup with a lightweight Uvicorn substitute."""

import json
import os
from pathlib import Path
import subprocess
import sys
from textwrap import dedent

import pytest


@pytest.mark.skipif(sys.platform != "linux", reason="Process monitor checks use /proc")
@pytest.mark.parametrize("title", [None, "", "kokoro-tts [GPU1, port 8880]"])
@pytest.mark.parametrize("download_model", [False, True])
def test_container_entrypoint_title_and_startup(
    tmp_path: Path, title: str | None, download_model: bool
) -> None:
    """Preserve the environment, interpreter, download step, and server settings."""
    entrypoint = Path(__file__).resolve().parents[2] / "docker/scripts/entrypoint.sh"
    (tmp_path / "uvicorn.py").write_text(
        dedent(
            '''\
            """Capture startup settings without loading the TTS model."""

            import json
            import os
            from pathlib import Path
            import sys

            from setproctitle import getproctitle


            def run(app: str, **kwargs: object) -> None:
                """Print startup arguments and externally visible process state.

                Args:
                    app: ASGI application import string.
                    **kwargs: Uvicorn configuration options.

                Example:
                    run("api.src.main:app", port=8880)
                """
                print(json.dumps({
                    "title": getproctitle(),
                    "cmdline": Path("/proc/self/cmdline").read_bytes().rstrip(b"\\0").decode(),
                    "environment": Path("/proc/self/environ").read_bytes().decode(),
                    "prefix": sys.prefix,
                    "app": app,
                    "settings": kwargs,
                    "downloaded": Path("downloaded").exists(),
                    "noenv": os.environ.get("SPT_NOENV"),
                }))
            '''
        ),
        encoding="utf-8",
    )
    (tmp_path / "download_model.py").write_text(
        'from pathlib import Path\nPath("downloaded").touch()\n', encoding="utf-8"
    )
    environment = os.environ.copy()
    environment.update(
        PATH=f"{Path(sys.executable).parent}{os.pathsep}{environment.get('PATH', '')}",
        PYTHONPATH=str(tmp_path),
        DOWNLOAD_MODEL=str(download_model).lower(),
        HOST="127.0.0.1",
        PORT="18880",
        ENTRYPOINT_TEST_SENTINEL="preserved-environment",
    )
    environment.pop("PROCESS_TITLE", None)
    if title is not None:
        environment["PROCESS_TITLE"] = title

    completed = subprocess.run(
        ["bash", str(entrypoint)],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    result = json.loads(completed.stdout)
    expected_title = title or "kokoro-tts"
    assert result["title"] == expected_title
    assert result["cmdline"] == expected_title
    assert "ENTRYPOINT_TEST_SENTINEL=preserved-environment\0" in result["environment"]
    assert result["prefix"] == sys.prefix
    assert result["app"] == "api.src.main:app"
    assert result["settings"] == {
        "host": "127.0.0.1",
        "port": 18880,
        "log_level": "debug",
    }
    assert result["downloaded"] is download_model
    assert result["noenv"] == "1"
