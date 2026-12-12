"""Test tiers. The fast tier (-m "not slow and not needs_data") runs in CI and before a commit; the full suite runs on
the workstation, where the git-ignored data folders exist. Re-measure (plan 2026-12-12, Task 5 Steps 1-2) when a file
moves past 30 s. test_tiers.py checks that every name here is a real file.

test_yaml_loader.py takes more than 30 s but is deliberately not in SLOW: it guards the catalogs that are tracked, and
CI ran it before the tiers existed."""
from pathlib import Path

import pytest

SLOW = {
    # more than 30 s in the full run on the workstation (2026-12-12)
    "test_app_overview.py",
    "test_business_processes_hierarchy.py",
    "test_flow_scope.py",
    "test_hide_application.py",
}
NEEDS_DATA = {
    # fail on a clean checkout (2026-12-12)
    "test_discovery.py",
}


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: the file takes more than 30 s (conftest.SLOW)")
    config.addinivalue_line("markers", "needs_data: the file needs git-ignored data folders (conftest.NEEDS_DATA)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        name = Path(str(item.fspath)).name
        if name in SLOW:
            item.add_marker(pytest.mark.slow)
        if name in NEEDS_DATA:
            item.add_marker(pytest.mark.needs_data)
