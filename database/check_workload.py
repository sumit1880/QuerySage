import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "backend" / ".env"
sys.path.insert(0, str(ROOT / "backend"))

from app.query_catalog import CATALOG, render  # noqa: E402

TIMEOUT_MS = 30000


def load_env_file() -> None:
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def readonly_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    parsed = urlparse(url)
    if parsed.username != "qs_readonly":
        raise RuntimeError(f"Expected qs_readonly role, got {parsed.username}")
    return url


def explain_query(conn: psycopg.Connection, sql_text: str, analyze: bool) -> dict:
    prefix = "EXPLAIN (ANALYZE, FORMAT JSON) " if analyze else "EXPLAIN (FORMAT JSON) "
    row = conn.execute(prefix + sql_text).fetchone()
    return row[0][0]


def main() -> None:
    load_env_file()
    url = readonly_url()

    summary_rows = []
    failures = []

    with psycopg.connect(
        url,
        options=f"-c statement_timeout={TIMEOUT_MS}",
        autocommit=True,
    ) as conn:
        for template in CATALOG:
            tid = template["id"]
            variants = template["variants"]
            count = len(variants)
            root_nodes: list[str] = []
            costs: list[float] = []
            analyzed_ms: dict[str, str] = {"first": "-", "last": "-"}

            for idx in range(count):
                sql_text = render(tid, idx)
                is_first = idx == 0
                is_last = idx == count - 1
                do_analyze = is_first or is_last
                try:
                    plan = explain_query(conn, sql_text, analyze=do_analyze)
                    root = plan["Plan"]["Node Type"]
                    if root not in root_nodes:
                        root_nodes.append(root)
                    costs.append(float(plan["Plan"]["Total Cost"]))
                    if do_analyze:
                        ms = plan["Plan"].get("Actual Total Time")
                        label = f"{ms:.2f}" if ms is not None else "n/a"
                        if is_first:
                            analyzed_ms["first"] = label
                        if is_last:
                            analyzed_ms["last"] = label
                except Exception as exc:
                    err_line = str(exc).splitlines()[0]
                    failures.append(f"{tid}[v{idx}]: {err_line}")
                    if is_first:
                        analyzed_ms["first"] = "FAIL"
                    if is_last:
                        analyzed_ms["last"] = "FAIL"

            cost_range = (
                f"{min(costs):.1f} .. {max(costs):.1f}" if costs else "n/a"
            )
            summary_rows.append(
                (
                    tid,
                    str(count),
                    ", ".join(root_nodes) if root_nodes else "NONE",
                    cost_range,
                    f"{analyzed_ms['first']} / {analyzed_ms['last']}",
                )
            )

    headers = (
        "ID",
        "Variants",
        "Root Node Types",
        "Est. Cost Range",
        "Actual ms (first / last)",
    )
    widths = [
        max(len(headers[i]), *(len(r[i]) for r in summary_rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in summary_rows:
        print(fmt.format(*row))

    if failures:
        print("\nFAILURES / TIMEOUTS:")
        for item in failures:
            print(f"  - {item}")
        sys.exit(1)
    else:
        print("\nAll workload queries explained and analyzed without timeouts or errors.")


if __name__ == "__main__":
    main()
