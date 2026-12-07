"""ingestion tables in alembic, plus who owns each employee profile and document

Revision ID: 20261030_ingestion
Revises: 20261025_access
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "20261030_ingestion"
down_revision = "20261025_access"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parent.parent / "sql" / "0002_ingestion_schema.sql"


# splits the sql file into statements, but keeps $$ function bodies in one piece
def _statements(sql: str) -> list[str]:
    lines = [ln for ln in sql.splitlines() if not ln.lstrip().startswith("--")]
    statements, current, in_body = [], [], False
    for line in lines:
        current.append(line)
        if line.count("$$") % 2:
            in_body = not in_body
        if not in_body and line.rstrip().endswith(";"):
            statements.append("\n".join(current).strip())
            current = []
    return [s for s in statements if s]


def upgrade() -> None:
    bind = op.get_bind()

    # fresh databases never got these tables (only database/init/001_schema.sql made them),
    # databases set up from that file already have them, so only build what's missing
    if not sa.inspect(bind).has_table("employees", schema="public"):
        for statement in _statements(SQL_FILE.read_text()):
            bind.exec_driver_sql(statement)

    # the login account that owns an employee profile (the departing employee themself)
    op.execute(
        "ALTER TABLE public.employees ADD COLUMN IF NOT EXISTS user_id uuid UNIQUE "
        "REFERENCES public.users(user_id) ON DELETE SET NULL"
    )
    # who uploaded the file, can be an admin uploading for someone else
    op.execute(
        "ALTER TABLE public.documents ADD COLUMN IF NOT EXISTS uploaded_by uuid "
        "REFERENCES public.users(user_id) ON DELETE SET NULL"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS documents_uploaded_by_idx ON public.documents(uploaded_by)"
    )
    # new files start private (prd + wireframe), 'internal' rows already act private
    op.execute("ALTER TABLE public.documents ALTER COLUMN confidentiality SET DEFAULT 'private'")

    # grants for a user that gets deleted should go with them
    # NOT VALID so old rows pointing at missing users don't block the migration
    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'document_access_user_id_fkey')
        THEN
            ALTER TABLE public.document_access ADD CONSTRAINT document_access_user_id_fkey
                FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE NOT VALID;
        END IF;
    END $$""")


# undoes the ownership changes, the tables stay since older setups made them outside alembic
def downgrade() -> None:
    op.execute(
        "ALTER TABLE public.document_access DROP CONSTRAINT IF EXISTS document_access_user_id_fkey"
    )
    op.execute("ALTER TABLE public.documents ALTER COLUMN confidentiality SET DEFAULT 'internal'")
    op.execute("DROP INDEX IF EXISTS public.documents_uploaded_by_idx")
    op.execute("ALTER TABLE public.documents DROP COLUMN IF EXISTS uploaded_by")
    op.execute("ALTER TABLE public.employees DROP COLUMN IF EXISTS user_id")
