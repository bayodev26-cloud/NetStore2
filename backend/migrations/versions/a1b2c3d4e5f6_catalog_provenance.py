"""catalog provenance, search terms and sync state

Revision ID: a1b2c3d4e5f6
Revises: 6b2eac27a3cc
Create Date: 2026-12-24 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "a1b2c3d4e5f6"
down_revision = "6b2eac27a3cc"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("products", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("source_url", sa.String(length=500), nullable=True))
        batch_op.add_column(sa.Column("source_price", sa.Numeric(precision=12, scale=2), nullable=True))
        batch_op.add_column(sa.Column("source_currency", sa.String(length=3), nullable=True))
        batch_op.add_column(sa.Column("fx_rate", sa.Numeric(precision=14, scale=6), nullable=True))
        batch_op.add_column(sa.Column("search_terms", sa.Text(), nullable=False, server_default=""))
        batch_op.create_index(batch_op.f("ix_products_source"), ["source"], unique=False)

    op.create_table(
        "catalog_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("sources_json", sa.Text(), nullable=False),
        sa.Column("fx_json", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade():
    op.drop_table("catalog_state")
    with op.batch_alter_table("products", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_products_source"))
        batch_op.drop_column("search_terms")
        batch_op.drop_column("fx_rate")
        batch_op.drop_column("source_currency")
        batch_op.drop_column("source_price")
        batch_op.drop_column("source_url")
        batch_op.drop_column("source")
