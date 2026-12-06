"""Shared pytest fixtures. Tests never touch the network or download models."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ARTIFACTS = ROOT / "artifacts"


def _load(name):
    return json.loads((ARTIFACTS / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def examples():
    return _load("examples.json")


@pytest.fixture(scope="session")
def chunks():
    return _load("chunks.json")


@pytest.fixture(scope="session")
def candidates():
    return _load("candidates.json")


@pytest.fixture(scope="session")
def labeled():
    return _load("labeled_features.json")


@pytest.fixture(scope="session")
def splits():
    return _load("splits.json")


@pytest.fixture(scope="session")
def adaptive_selection():
    return _load("adaptive_selection.json")


@pytest.fixture(scope="session")
def utility_metrics():
    return _load("utility_metrics.json")
