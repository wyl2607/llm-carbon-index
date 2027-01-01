"""Tests for the retry behavior of data-refresh-automerge's queue step."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[1] / ".github" / "workflows" / "data-refresh-automerge.yml"
)


def _merge_script() -> str:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = doc["jobs"]["queue"]["steps"]
    step = next(s for s in steps if s.get("name") == "Queue squash auto-merge")
    return step["run"]


def test_queue_merge_retries_with_state_check_and_bounded_backoff():
    script = _merge_script()
    assert re.search(r"MAX_ATTEMPTS=4\b", script)
    assert re.search(r"DELAYS=\((\d+)\s+(\d+)\s+(\d+)\)", script)
    delays = [int(v) for v in re.search(r"DELAYS=\((\d+)\s+(\d+)\s+(\d+)\)", script).groups()]
    assert delays == sorted(delays) and len(set(delays)) == len(delays)
    assert sum(delays) < 120
    assert re.search(r"timeout 15 gh pr view\b", script)
    assert "autoMergeRequest" in script
    assert 'state == "MERGED"' in script
    assert re.search(r"timeout 15 gh pr merge\b", script)
    assert script.rstrip().endswith("exit 1")
    assert 4 * (15 + 15) + sum(delays) < 160


def _write_fake_bin(tmp_path: Path) -> tuple[Path, Path]:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(
        """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
case "$1 $2" in
  "pr view")
    if [ "${GH_VIEW_MODE:-}" = "enabled" ]; then echo true; else echo false; fi
    exit 0
    ;;
  "pr merge")
    n=$(( $(cat "$FAKE_MERGE_COUNT" 2>/dev/null || echo 0) + 1 ))
    echo "$n" > "$FAKE_MERGE_COUNT"
    if [ "${GH_MERGE_MODE:-}" = "always_fail" ]; then exit 1; fi
    if [ "${GH_MERGE_MODE:-}" = "fail_once" ] && [ "$n" -eq 1 ]; then exit 1; fi
    exit 0
    ;;
esac
exit 0
""",
        encoding="utf-8",
    )
    sleep = bindir / "sleep"
    sleep.write_text(
        """#!/usr/bin/env bash
echo "$1" >> "$FAKE_SLEEP_LOG"
exit 0
""",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    sleep.chmod(0o755)
    return bindir, sleep


def _run_queue_script(tmp_path: Path, env_extra: dict[str, str]) -> subprocess.CompletedProcess:
    real_timeout = shutil.which("timeout")
    if real_timeout is None:
        pytest.skip("timeout command not available on this platform")
    bindir, _ = _write_fake_bin(tmp_path)
    timeout = bindir / "timeout"
    timeout.write_text(
        f"""#!/usr/bin/env bash
if [ "${{FAKE_TIMEOUT_MODE:-}}" = "always" ]; then exit 124; fi
exec {real_timeout!r} "$@"
""",
        encoding="utf-8",
    )
    timeout.chmod(0o755)
    env = os.environ.copy()
    env.update({
        "PATH": f"{bindir}:{env['PATH']}",
        "PR_NUMBER": "123",
        "REPOSITORY": "owner/repo",
        "FAKE_GH_LOG": str(tmp_path / "gh.log"),
        "FAKE_SLEEP_LOG": str(tmp_path / "sleep.log"),
        "FAKE_MERGE_COUNT": str(tmp_path / "merge_count"),
    })
    env.update(env_extra)
    return subprocess.run(  # noqa: S603
        ["bash", "-c", _merge_script()],  # noqa: S607
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


@pytest.mark.parametrize(
    ("env_extra", "expected_code", "view_count", "merge_count", "sleeps"),
    [
        ({}, 0, 1, 1, []),
        ({"GH_MERGE_MODE": "fail_once"}, 0, 2, 2, ["5"]),
        ({"GH_VIEW_MODE": "enabled"}, 0, 1, 0, []),
        ({"GH_MERGE_MODE": "always_fail"}, 1, 4, 4, ["5", "10", "20"]),
        ({"FAKE_TIMEOUT_MODE": "always"}, 1, 0, 0, ["5", "10", "20"]),
    ],
)
def test_queue_script_executes_with_fake_gh(
    tmp_path, env_extra, expected_code, view_count, merge_count, sleeps
):
    proc = _run_queue_script(tmp_path, env_extra)
    assert proc.returncode == expected_code, proc.stderr
    gh_calls = _lines(tmp_path / "gh.log")
    assert sum(1 for c in gh_calls if c.startswith("pr view ")) == view_count
    assert sum(1 for c in gh_calls if c.startswith("pr merge ")) == merge_count
    assert _lines(tmp_path / "sleep.log") == sleeps
