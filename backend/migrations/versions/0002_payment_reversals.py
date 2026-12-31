"""Add nullable reversal metadata without changing existing payments."""
from alembic import op
import sqlalchemy as sa

revision = "0002_payment_reversals"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("reversal_key", sa.String(128), nullable=True))
    op.add_column("payments", sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("payments") as batch:
        batch.create_unique_constraint("uq_payment_org_reversal_key", ["organization_id", "reversal_key"])


def downgrade() -> None:
    with op.batch_alter_table("payments") as batch:
        batch.drop_constraint("uq_payment_org_reversal_key", type_="unique")
        batch.drop_column("reversed_at")
        batch.drop_column("reversal_key")
