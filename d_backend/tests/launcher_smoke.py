"""Opt-in smoke test for the merged public launcher; no remote model calls.

Run from the repository after the frontend build:
    python -B -X utf8 -m d_backend.tests.launcher_smoke
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from d_backend.coach_api import read_config

ROOT = Path(__file__).resolve().parents[2]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(base, route):
    with OPENER.open(base + route, timeout=15) as response:
        raw = response.read().decode("utf-8")
        if response.headers.get_content_type() == "application/json":
            return json.loads(raw)
        return raw


def run_launch(profile, knowledge, mode_args, env, expected_mode, fixed_db=False):
    cmd = [sys.executable, "-B", "-X", "utf8", str(ROOT / "start.py"),
           "--port", "0", "--no-open", "--profile", str(profile),
           "--knowledge-root", str(knowledge), *mode_args]
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, encoding="utf-8")
    try:
        line = proc.stdout.readline()
        match = re.search(r"http://127\.0\.0\.1:\d+", line)
        assert match, "launcher did not report its loopback address: " + line[:150]
        base = match.group(0)
        health = get(base, "/x/v13-health")
        assert health["questions"] == 300 and health["provider"] == expected_mode
        assert health["knowledge"] == {"books": 0, "passages": 0}
        assert health["asr"] is False
        assert "data-de-studio" in get(base, "/")
        catalog = get(base, "/x/catalog")
        ids = {question["question_id"] for question in catalog["questions"]}
        assert len(ids) == 300 and "Q001" in ids and "Q300" in ids
        if fixed_db:
            try:
                get(base, "/x/model-config")
            except urllib.error.HTTPError as exc:
                assert exc.code == 404
            else:
                raise AssertionError("custom database must not permit a mode/database switch")
        else:
            config = get(base, "/x/model-config")
            assert config["mode"] == expected_mode
            assert config["enabled"] and config["token"]
            assert "MODEL_API_KEY" not in config and "api_key" not in config
            assert "launcher-smoke-placeholder" not in json.dumps(config)
        # No generation requests in this smoke test; configured mode only checks startup
        # with a synthetic key and loopback-only URL.
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=20)
        finally:
            proc.stdout.close()


def main():
    if not (ROOT / "e_frontend/dist/index.html").is_file():
        raise SystemExit("Build the E frontend before the launcher smoke test.")
    assert read_config(ROOT / ".env.example", {})["MODEL_MODE"] == "demo"
    # A fake, complete model configuration proves implicit startup still ignores it.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("MODEL_") and k not in {"DE_ASR_MODEL", "JJ_V11_KB"}}
    env.update({
        "MODEL_MODE": "compatible", "MODEL_BASE_URL": "http://127.0.0.1:9",
        "MODEL_API_KEY": "launcher-smoke-placeholder", "MODEL_NAME": "local-smoke",
        "MODEL_WIRE_API": "chat", "MODEL_REASONING_EFFORT": "",
        "MODEL_VERBOSITY": "", "MODEL_TIMEOUT_SECONDS": "5",
        "MODEL_JSON_MODE": "format",
    })
    with tempfile.TemporaryDirectory(prefix="v13-launcher-") as name:
        root = Path(name)
        profile, knowledge = root / "profile", root / "empty-c"
        knowledge.mkdir()
        run_launch(profile, knowledge, [], env, "demo")
        assert (profile / "demo.sqlite3").is_file()
        assert not (profile / "practice.sqlite3").exists()
        run_launch(profile, knowledge, ["--configured"], env, "compatible")
        assert (profile / "practice.sqlite3").is_file()
        custom = root / "custom.sqlite3"
        run_launch(profile, knowledge, ["--demo", "--db", str(custom)], env,
                   "demo", fixed_db=True)
        assert custom.is_file()
    if os.name == "nt":
        # Run the real batch entry's --help (non-interactive, no server or network).
        help_result = subprocess.run(["cmd.exe", "/d", "/c",
                                      str(ROOT / "启动陪练_Windows.cmd"), "--help"],
                                     cwd=ROOT, capture_output=True, timeout=20)
        assert help_result.returncode == 0
        assert b"--configured" in help_result.stdout and b"--profile" in help_result.stdout
    print("launcher smoke PASS: default demo ignores API variables; configured opt-in; "
          "separate databases; custom DB fixed; empty knowledge/ASR honest; "
          "E catalog 300; Windows launcher help (Windows only).")


if __name__ == "__main__":
    main()
