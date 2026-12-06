"""R10: artifact paths must not depend on the process's current working directory.

Offline and read-only: nothing is written to artifacts/, no models are loaded.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ARTIFACTS, ROOT

from adaptive_rag import pipeline

ENV_VAR = "CONTEXTLAB_ARTIFACTS"

# Run in a fresh interpreter so ARTIFACTS is computed at import time from that cwd.
PROBE = (
    "import json; from adaptive_rag import pipeline; "
    "print(json.dumps({'artifacts': str(pipeline.ARTIFACTS), "
    "'root': str(pipeline.PROJECT_ROOT), "
    "'n_splits': {k: len(v) for k, v in pipeline.read_json('splits.json').items()}}))"
)


def _probe(cwd: Path, env_value: str | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k != ENV_VAR}
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["HF_HUB_OFFLINE"] = "1"
    if env_value is not None:
        env[ENV_VAR] = env_value
    out = subprocess.run(
        [sys.executable, "-c", PROBE], cwd=cwd, env=env, capture_output=True, text=True, timeout=120, check=True
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


# ---- resolve_artifacts_dir (pure) --------------------------------------------

def test_project_root_is_repo_root():
    assert pipeline.PROJECT_ROOT == ROOT
    assert (pipeline.PROJECT_ROOT / "adaptive_rag" / "pipeline.py").is_file()


def test_default_is_repo_artifacts_and_absolute():
    path = pipeline.resolve_artifacts_dir({})
    assert path == ROOT / "artifacts" == ARTIFACTS
    assert path.is_absolute()


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_env_value_falls_back_to_default(blank):
    assert pipeline.resolve_artifacts_dir({ENV_VAR: blank}) == ROOT / "artifacts"


def test_relative_env_value_resolves_against_project_root():
    assert pipeline.resolve_artifacts_dir({ENV_VAR: "runs/exp-x"}) == ROOT / "runs" / "exp-x"


def test_absolute_env_value_is_used_as_is(tmp_path):
    assert pipeline.resolve_artifacts_dir({ENV_VAR: str(tmp_path)}) == tmp_path


def test_home_in_env_value_is_expanded():
    assert pipeline.resolve_artifacts_dir({ENV_VAR: "~/ctxlab"}) == Path.home() / "ctxlab"


# ---- import-time behaviour from different working directories ----------------

def test_artifacts_same_from_repo_root_and_other_cwd(tmp_path):
    from_root = _probe(ROOT)
    from_elsewhere = _probe(tmp_path)
    expected = str(ROOT / "artifacts")
    assert from_root["artifacts"] == from_elsewhere["artifacts"] == expected
    assert from_root["root"] == from_elsewhere["root"] == str(ROOT)
    # read_json found the committed artifact from both locations.
    assert from_root["n_splits"] == from_elsewhere["n_splits"] == {"train": 350, "validation": 75, "test": 75}


def test_relative_env_override_ignores_cwd(tmp_path):
    # A relative override resolves against the repo, so "artifacts" names the same
    # directory from any cwd (tmp_path has no artifacts/ of its own).
    assert _probe(tmp_path, "artifacts")["artifacts"] == str(ROOT / "artifacts")


# ---- consumers use the shared path -------------------------------------------

def test_health_ignores_artifacts_dir_in_cwd(tmp_path, monkeypatch):
    """A decoy artifacts/ in the cwd must not make /health report ready."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from adaptive_rag.api import app

    decoy = tmp_path / "artifacts"
    decoy.mkdir()
    for name in ("hotpot.faiss", "chunks.json", "utility_xgb.json"):
        (decoy / name).write_text("decoy")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "ARTIFACTS", ROOT / "artifacts")  # repo copy lacks hotpot.faiss
    body = TestClient(app).get("/health").json()
    assert body["retrieval_artifacts_ready"] is False


def test_health_follows_configured_artifacts_dir(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from adaptive_rag.api import app

    configured = tmp_path / "configured"
    configured.mkdir()
    for name in ("hotpot.faiss", "chunks.json", "utility_xgb.json"):
        (configured / name).write_text("stub")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(pipeline, "ARTIFACTS", configured)
    assert TestClient(app).get("/health").json()["retrieval_artifacts_ready"] is True


def test_read_json_from_other_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "ARTIFACTS", ROOT / "artifacts")
    assert len(pipeline.read_json("examples.json")) == 500
