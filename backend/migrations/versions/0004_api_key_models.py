"""models each API key may call by name"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_key_models",
        sa.Column("api_key_id", sa.Integer(), nullable=False),
        sa.Column("model_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["api_key_id"], ["api_keys.id"], name=op.f("fk_api_key_models_api_key_id_api_keys"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["model_id"], ["models.id"], name=op.f("fk_api_key_models_model_id_models"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("api_key_id", "model_id", name=op.f("pk_api_key_models")),
    )


def downgrade() -> None:
    op.drop_table("api_key_models")
