"""Tests for backend selection and provisioning.

These never launch a browser: a test suite must not require Chromium. They check the
decision logic, which is where the bugs were.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ferrule.engine import browser as B


def test_venv_dir_is_under_the_user_home():
    assert B.VENV_DIR.endswith(os.path.join(".ferrule", "venv"))
    assert B.VENV_DIR.startswith(os.path.expanduser("~"))


def test_available_returns_a_reason_when_it_fails():
    ok, reason = B.available()
    assert isinstance(ok, bool)
    if not ok:
        assert reason, "a failure must say why"


def test_available_is_cached_after_the_first_probe():
    B.available()
    ok, _ = B.available()
    assert "ok" in B._PROBE_STATE


def test_node_probe_path_points_at_a_real_file_or_none():
    p = B.node_probe_path()
    assert p is None or os.path.exists(p)


def test_node_available_explains_what_is_missing():
    ok, reason = B.node_available()
    if not ok:
        assert "node" in reason or "playwright-core" in reason or "probe.js" in reason


def test_provision_returns_a_message_either_way():
    # A provision attempt may succeed or fail depending on the machine, and it may
    # install. Only run it when a caller has opted in, but always check the shape.
    if os.environ.get("FERRULE_TEST_PROVISION") == "1":
        ok, msg = B.provision_venv()
        assert isinstance(ok, bool) and msg
    else:
        assert B.provision_venv.__doc__ and "Returns" in B.provision_venv.__doc__


def test_working_interpreter_is_none_or_an_existing_path():
    py = B.working_interpreter()
    if py is not None:
        assert os.path.exists(py), py
