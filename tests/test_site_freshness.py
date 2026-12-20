"""Ensure docs/index.html static replay stays in sync with the pipeline and gate."""

from pathlib import Path
import importlib.util


def test_docs_index_html_is_fresh():
    repo_root = Path(__file__).resolve().parents[1]
    script_path = repo_root / "scripts" / "build_site.py"
    spec = importlib.util.spec_from_file_location("build_site", script_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)

    site_file = repo_root / "docs" / "index.html"
    assert site_file.exists(), "docs/index.html missing; run python scripts/build_site.py"
    assert site_file.read_text(encoding="utf-8") == mod.render_html(), (
        "docs/index.html is stale; run python scripts/build_site.py"
    )
