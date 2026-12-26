"""The page's routes run the code of an update. Hermes imports `dashboard/plugin_api.py` again after one;
that import must not answer from the package an earlier import left in `sys.modules`, and a request
still running in the earlier import keeps its own code.
"""

import importlib.util
import json
import pathlib
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture
def folder(tmp_path):
    pytest.importorskip("fastapi")
    copy = tmp_path / "coolifybruecke"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("tests", "docs", "__pycache__"))
    return copy


def load_routes(folder):
    spec = importlib.util.spec_from_file_location("hermes_dashboard_plugin_coolifybruecke",
                                                  folder / "dashboard" / "plugin_api.py")
    routes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(routes)
    routes._get_setting = lambda key, default=None: default
    routes._get_secret = lambda name: None
    return routes


def answers(routes):
    return json.loads(routes.setup().body)["title_from"]


def release(folder, word):
    path = folder / "__init__.py"
    source = (ROOT / "__init__.py").read_text(encoding="utf-8")
    path.write_text(source + f"""

_shipped_setup = api_setup


def api_setup(*args):
    status, body = _shipped_setup(*args)
    return status, {{**body, "title_from": "{word}"}}
""", encoding="utf-8")


def test_the_routes_run_the_updated_code_and_the_old_import_keeps_its_own(folder):
    release(folder, "old")
    before = load_routes(folder)
    assert answers(before) == "old"
    release(folder, "new")
    after = load_routes(folder)
    assert answers(after) == "new"
    assert answers(before) == "old"


def test_an_update_whose_code_does_not_load_fails_at_the_import(folder):
    """Hermes keeps the routes it has only when importing the new file fails."""
    (folder / "__init__.py").write_text("raise ImportError('half an update')\n", encoding="utf-8")
    with pytest.raises(ImportError, match="half an update"):
        load_routes(folder)


def test_a_release_changes_what_hermes_watches_to_load_the_routes_again(folder):
    revision = pytest.importorskip("hermes_cli.plugins_revision")
    before = revision.source_digest(folder / "dashboard")
    manifest = folder / "dashboard" / "manifest.json"
    body = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps({**body, "version": "99.0.0"}), encoding="utf-8")
    assert revision.source_digest(folder / "dashboard") != before
