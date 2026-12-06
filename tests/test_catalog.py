import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.query_catalog import CATALOG, list_templates, render  # noqa: E402


def test_catalog_has_20_templates():
    assert len(CATALOG) == 20
    assert len(list_templates()) == 20


def test_each_template_has_at_least_12_variants():
    for template in CATALOG:
        assert len(template["variants"]) >= 12, (
            f"{template['id']} has {len(template['variants'])} variants"
        )


def test_all_variants_render_nonempty_sql():
    for template in CATALOG:
        tid = template["id"]
        for idx in range(len(template["variants"])):
            sql = render(tid, idx)
            assert isinstance(sql, str)
            assert len(sql.strip()) > 0
