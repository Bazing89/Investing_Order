"""baseline schema

Revision ID: 378d3c27dc48
Revises:
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "378d3c27dc48"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SQL_FILE = Path(__file__).resolve().parent.parent / "sql" / "0001_baseline.sql"


# drop comment lines, then split the sql file into single statements
def _statements(sql: str) -> list[str]:
    lines = [ln for ln in sql.splitlines() if not ln.lstrip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";\n") if s.strip()]


# build the original tables by running the baseline sql file
def upgrade() -> None:
    bind = op.get_bind()
    for statement in _statements(SQL_FILE.read_text()):
        bind.exec_driver_sql(statement)


# remove the original tables, children first
def downgrade() -> None:
    for table in ("workspace.chunks", "workspace.sections", "workspace.documents", "public.users"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
