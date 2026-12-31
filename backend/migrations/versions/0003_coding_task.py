"""coding task"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A new database is left empty here, because seed.py only fills it when there are no endpoints.
    op.execute(
        "INSERT INTO endpoints (task, model_id, prompt, enabled) SELECT 'coding', NULL, '', true "
        "WHERE EXISTS (SELECT 1 FROM endpoints) AND NOT EXISTS (SELECT 1 FROM endpoints WHERE task = 'coding')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM endpoints WHERE task = 'coding'")
