"""Copy every row from the local SQLite database into Postgres (e.g. Neon).

    python scripts/migrate_sqlite_to_postgres.py \
        --source sqlite:///data/vidyasaathi.db \
        --target "$NEON_DATABASE_URL"            # or omit: uses DATABASE_URL

Creates the schema on the target, then copies tables parent-first so foreign
keys hold. Rows already on the target (same primary key) are skipped, so the
script can be re-run safely after an interruption. Credentials are never printed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=f"sqlite:///{ROOT / 'data' / 'vidyasaathi.db'}")
    ap.add_argument("--target", default=None, help="Postgres URL; defaults to DATABASE_URL")
    ap.add_argument("--batch", type=int, default=500)
    args = ap.parse_args()

    target = args.target or os.getenv("DATABASE_URL", "")
    if not target.startswith(("postgres://", "postgresql")):
        sys.exit("Target must be a postgres URL (pass --target or set DATABASE_URL).")
    # The app's engine module reads DATABASE_URL at import, so point it at the target.
    os.environ["DATABASE_URL"] = target

    from sqlalchemy import create_engine, func, select
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from modules.backend.src.db import models  # noqa: F401  (registers tables)
    from modules.backend.src.db.base import Base, engine as dst

    src = create_engine(args.source)
    host = dst.url.host or "local socket"
    print(f"Creating schema on {host} …")
    Base.metadata.create_all(dst)

    total = 0
    with src.connect() as s_conn, dst.begin() as d_conn:
        for table in Base.metadata.sorted_tables:  # parents before children
            try:
                rows = s_conn.execute(select(table)).mappings().all()
            except Exception:  # table added after this SQLite file was created
                print(f"  {table.name:<22} not in source (new table), created empty")
                continue
            cols = {c.name for c in table.columns}
            before = d_conn.execute(select(func.count()).select_from(table)).scalar() or 0
            for i in range(0, len(rows), args.batch):
                chunk = [{k: v for k, v in r.items() if k in cols} for r in rows[i:i + args.batch]]
                if chunk:
                    d_conn.execute(pg_insert(table).values(chunk).on_conflict_do_nothing())
            copied = (d_conn.execute(select(func.count()).select_from(table)).scalar() or 0) - before
            total += copied
            print(f"  {table.name:<22} {copied:>6} new / {len(rows)} in source")
    print(f"Done: {total} rows copied to {host}.")


if __name__ == "__main__":
    main()
