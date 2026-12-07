"""When someone left the company

Revision ID: 20261204_account_exit
Revises: 20261203_merge_questions_admin

users.left_at is set when someone leaves the company (they say so themselves, or an admin marks
them), and cleared if an admin reopens the account. While it's set they can't sign in, and
their documents and personas stay, still under their name (services/accounts.py).
"""

from alembic import op

revision = "20261204_account_exit"
down_revision = "20261203_merge_questions_admin"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE public.users ADD COLUMN left_at timestamptz;")


def downgrade() -> None:
    op.execute("ALTER TABLE public.users DROP COLUMN left_at;")
