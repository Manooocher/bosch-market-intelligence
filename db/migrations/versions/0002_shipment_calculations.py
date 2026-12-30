"""Stored shipment calculations, and the rate of a monitor run under a name with its unit.

Additive: the crawler deployed before this revision keeps working on the new schema.
"""

import sqlalchemy as sa
from alembic import op
from alembic.util import CommandError
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"

TIMESTAMP = sa.DateTime(timezone=True)


def upgrade():
    op.add_column("monitor_runs", sa.Column("exchange_rate_toman_per_usdt", sa.BigInteger()))
    op.create_table(
        "shipment_calculations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shipment_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("rate_toman_per_usd", sa.BigInteger(), nullable=False),
        sa.Column("rate_toman_per_usdt", sa.BigInteger()),
        sa.Column("rate_source", sa.Text(), nullable=False),
        sa.Column("rate_at", TIMESTAMP, nullable=False),
        sa.Column("rate_entered_by", sa.Text()),
        sa.Column("conversion_basis", sa.Text(), nullable=False),
        sa.Column("spread_toman_per_usd", sa.BigInteger()),
        sa.Column("inputs", postgresql.JSONB(), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.Column("calculated_at", TIMESTAMP, nullable=False),
        sa.PrimaryKeyConstraint("id", name="shipment_calculations_pkey"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], name="shipment_calculations_shipment_id_fkey"),
        sa.UniqueConstraint("shipment_id", "revision", name="uq_shipment_calculation_revision"),
        sa.CheckConstraint("rate_source IN ('tabdeal', 'monitor', 'manual')", name="chk_calculation_rate_source"),
        sa.CheckConstraint("rate_source <> 'manual' OR coalesce(rate_entered_by, '') <> ''",
                           name="chk_calculation_manual_rate_user"),
    )


def downgrade():
    op.execute("LOCK TABLE shipment_calculations, monitor_runs IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM shipment_calculations")):
        raise CommandError("shipment_calculations holds stored results: a downgrade would delete them. Nothing was changed.")
    if op.get_bind().scalar(sa.text("SELECT count(exchange_rate_toman_per_usdt) FROM monitor_runs")):
        raise CommandError("monitor_runs.exchange_rate_toman_per_usdt has values: only they tell correct USD prices "
                           "from the ones that are 10 times too high. Nothing was changed.")
    op.drop_table("shipment_calculations")
    op.drop_column("monitor_runs", "exchange_rate_toman_per_usdt")
