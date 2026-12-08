"""The matchday gate must check upstream-backed endpoints, not only the API root."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def matchday_sandbox(tmp_path):
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    (root / ".venv" / "bin").mkdir(parents=True)
    shutil.copyfile(Path("scripts/matchday.sh"), root / "scripts" / "matchday.sh")
    (root / ".venv" / "bin" / "activate").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls"
    os.mkfifo(tmp_path / "ready")
    for name, body in {
        "curl": (
            "printf 'curl %s\\n' \"$*\" >> \"$CALLS\"\n"
            "case \"$*\" in *'/v2/'*) "
            "if [ \"${PREFLIGHT_HANDSHAKE:-0}\" = 1 ]; then "
            "read token < \"${CALLS%/*}/ready\"; head -c 131072 /dev/zero; fi;; esac\n"
            "printf '{}\\n'\n"
        ),
        "vct": (
            "printf 'vct %s\\n' \"$*\" >> \"$CALLS\"\n"
            "if [ -f \"$UPDATE_MARKER\" ]; then exit \"$UPDATE_SECOND\"; fi\n"
            ": > \"$UPDATE_MARKER\"\nexit \"$UPDATE_FIRST\"\n"
        ),
        "python": (
            "printf 'python %s\\n' \"$*\" >> \"$CALLS\"\n"
            "case \"$*\" in\n"
            "  scripts/check_vlrgg_feed.py) "
            "if [ \"${PREFLIGHT_HANDSHAKE:-0}\" = 1 ]; then "
            "printf 'ready\\n' > \"${CALLS%/*}/ready\"; fi; "
            "cat > /dev/null; exit $?;;\n"
            "  scripts/grade_predictions.py) exit \"$GRADE_STATUS\";;\n"
            "  -m\\ vct_quant.agent_icons) exit \"$ICONS_STATUS\";;\n"
            "  -m\\ vct_quant.player_photos) exit \"$PHOTOS_STATUS\";;\n"
            "  -m\\ vct_quant.search_index) exit \"$SEARCH_STATUS\";;\n"
            "esac\nexit 0\n"
        ),
        "sleep": "printf 'sleep %s\\n' \"$*\" >> \"$CALLS\"\n",
    }.items():
        path = bin_dir / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def run(**statuses):
        env = os.environ | {
            "PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(calls),
            "UPDATE_MARKER": str(tmp_path / "updated"), "VCT_MATCHDAY_UNTIL": "2099-12-31",
            "UPDATE_FIRST": "0", "UPDATE_SECOND": "0", "GRADE_STATUS": "0",
            "ICONS_STATUS": "0", "PHOTOS_STATUS": "0", "SEARCH_STATUS": "0",
            "PREFLIGHT_HANDSHAKE": "0",
        } | {key: str(value) for key, value in statuses.items()}
        result = subprocess.run(["/bin/bash", str(root / "scripts" / "matchday.sh")],
                                cwd=tmp_path, env=env, timeout=5, check=False)
        return result, calls.read_text().splitlines(), (root / "data/interim/matchday.log").read_text().splitlines()

    return run


def test_matchday_grading_failure_stops_after_successful_update(matchday_sandbox):
    result, calls, log = matchday_sandbox(GRADE_STATUS=7)
    assert result.returncode == 1
    assert "prediction grading failed; update succeeded" in log
    assert calls.count("vct update") == 1
    assert calls.count("python scripts/grade_predictions.py") == 1
    assert not any(call.startswith("sleep ") or call.startswith("python -m ") for call in calls)


def test_matchday_preflight_consumes_input_after_checker_starts(matchday_sandbox):
    result, calls, log = matchday_sandbox(PREFLIGHT_HANDSHAKE=1, GRADE_STATUS=7)
    assert result.returncode == 1
    assert calls.count("python scripts/check_vlrgg_feed.py") == 2
    assert calls.count("vct update") == 1
    assert calls.count("python scripts/grade_predictions.py") == 1
    assert "prediction grading failed; update succeeded" in log


def test_matchday_optional_refresh_failures_are_nonfatal(matchday_sandbox):
    result, calls, log = matchday_sandbox(ICONS_STATUS=1, PHOTOS_STATUS=2, SEARCH_STATUS=3)
    assert result.returncode == 0
    assert calls[-4:] == ["python scripts/grade_predictions.py", "python -m vct_quant.agent_icons",
                          "python -m vct_quant.player_photos", "python -m vct_quant.search_index"]
    assert "agent icon refresh failed; keeping cached icons" in log
    assert "player photo refresh failed; keeping cached photos" in log
    assert "search index refresh failed; keeping cached index" in log


def test_matchday_retries_failed_update_before_grading(matchday_sandbox):
    result, calls, _ = matchday_sandbox(UPDATE_FIRST=1)
    assert result.returncode == 0
    assert [call for call in calls if call.startswith(("vct ", "sleep ")) or
            call == "python scripts/grade_predictions.py"] == [
                "vct update", "sleep 60", "vct update", "python scripts/grade_predictions.py"]


def test_matchday_two_failed_updates_never_grade(matchday_sandbox):
    result, calls, _ = matchday_sandbox(UPDATE_FIRST=1, UPDATE_SECOND=2)
    assert result.returncode != 0
    assert [call for call in calls if call.startswith(("vct ", "sleep "))] == [
        "vct update", "sleep 60", "vct update"]
    assert "python scripts/grade_predictions.py" not in calls
    assert not any(call.startswith("python -m ") for call in calls)


def test_matchday_success_reaches_grading_in_scratch_checkout(tmp_path):
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    (root / ".venv" / "bin").mkdir(parents=True)
    shutil.copyfile(Path("scripts/matchday.sh"), root / "scripts" / "matchday.sh")
    (root / ".venv" / "bin" / "activate").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls"
    for name, body in {
        "curl": "#!/bin/sh\nprintf '{}\\n'\n",
        "vct": "#!/bin/sh\nprintf 'vct %s\\n' \"$*\" >> \"$CALLS\"\n",
        "python": ("#!/bin/sh\nprintf 'python %s\\n' \"$*\" >> \"$CALLS\"\n"
                   "if [ \"$*\" = scripts/check_vlrgg_feed.py ]; then cat > /dev/null; fi\n"),
    }.items():
        path = bin_dir / name
        path.write_text(body)
        path.chmod(0o755)
    env = os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(calls),
                        "VCT_MATCHDAY_UNTIL": "2099-12-31"}
    result = subprocess.run(["/bin/bash", str(root / "scripts" / "matchday.sh")],
                            cwd=tmp_path, env=env, timeout=5, check=False)
    assert result.returncode == 0
    commands = calls.read_text().splitlines()
    assert commands.count("vct update") == 1
    assert commands.index("vct update") < commands.index("python scripts/grade_predictions.py")


@pytest.mark.parametrize("failed_endpoint", ["events", "upcoming"])
def test_matchday_skips_update_when_source_endpoint_is_down(tmp_path, failed_endpoint):
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    (root / ".venv" / "bin").mkdir(parents=True)
    shutil.copyfile(Path("scripts/matchday.sh"), root / "scripts" / "matchday.sh")
    shutil.copyfile(Path("scripts/check_vlrgg_feed.py"), root / "scripts" / "check_vlrgg_feed.py")
    (root / ".venv" / "bin" / "activate").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # matchday.sh calls `python` after sourcing the venv; the stub venv has none.
    (bin_dir / "python").symlink_to(sys.executable)
    calls = tmp_path / "calls"
    for name, body in {
        "curl": ("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$CALLS\"\n"
                 "case \"$*\" in\n"
                 f"  *'/v2/{'events' if failed_endpoint == 'events' else 'match?q=upcoming'}'*) exit 22;;\n"
                 "  *'/v2/'*) printf '%s\\n' '{\"status\":\"success\",\"data\":{\"status\":200,\"segments\":[]}}';;\n"
                 "esac\nexit 0\n"),
        "vct": "#!/bin/sh\nprintf 'vct %s\\n' \"$*\" >> \"$CALLS\"\nexit 0\n",
    }.items():
        path = bin_dir / name
        path.write_text(body)
        path.chmod(0o755)
    env = os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(calls),
                        "VCT_MATCHDAY_UNTIL": "2099-12-31"}
    result = subprocess.run(["/bin/bash", str(root / "scripts" / "matchday.sh")],
                            cwd=tmp_path, env=env, timeout=5, check=False)
    log = (root / "data" / "interim" / "matchday.log").read_text()
    assert result.returncode == 1
    assert f"{failed_endpoint} feed unavailable" in log
    assert "vct update" not in calls.read_text()
    assert "python scripts/grade_predictions.py" not in calls.read_text()


def test_matchday_skips_http_200_error_envelope_before_any_write(tmp_path):
    """The root and HTTP status can be healthy while the upstream payload fails."""
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    (root / ".venv" / "bin").mkdir(parents=True)
    shutil.copyfile(Path("scripts/matchday.sh"), root / "scripts" / "matchday.sh")
    shutil.copyfile(Path("scripts/check_vlrgg_feed.py"), root / "scripts" / "check_vlrgg_feed.py")
    (root / ".venv" / "bin" / "activate").write_text("")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # matchday.sh calls `python` after sourcing the venv; the stub venv has none.
    (bin_dir / "python").symlink_to(sys.executable)
    calls = tmp_path / "calls"
    curl = bin_dir / "curl"
    curl.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$CALLS\"\n"
                    "case \"$*\" in\n"
                    "  *'/v2/events?page=1'*) printf '%s\\n' '{\"status\":\"error\",\"data\":{\"segments\":[]}}';;\n"
                    "  *'/v2/match?q=upcoming'*) printf '%s\\n' '{\"status\":\"success\",\"data\":{\"status\":200,\"segments\":[]}}';;\n"
                    "esac\n")
    curl.chmod(0o755)
    vct = bin_dir / "vct"
    vct.write_text("#!/bin/sh\nprintf 'vct %s\\n' \"$*\" >> \"$CALLS\"\n")
    vct.chmod(0o755)
    env = os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(calls),
                        "VCT_MATCHDAY_UNTIL": "2099-12-31"}
    result = subprocess.run(["/bin/bash", str(root / "scripts" / "matchday.sh")],
                            cwd=tmp_path, env=env, timeout=5, check=False)
    log = (root / "data" / "interim" / "matchday.log").read_text()
    assert result.returncode == 1
    assert "events feed unavailable" in log
    assert "vct update" not in calls.read_text()
