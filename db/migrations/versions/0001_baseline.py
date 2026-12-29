"""Baseline: the schema as it was before Alembic, including what the files in legacy/ added."""

import sqlalchemy as sa
from alembic import op
from alembic.util import CommandError
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None

TABLES = {
    "latest_prices", "market_snapshot", "match_candidates", "matching_logs", "monitor_log", "monitor_runs",
    "product_status", "proxy_sessions", "review_queue", "seller_snapshot", "shipment_costs", "shipment_items",
    "shipments", "watch_list",
}
TIMESTAMP = sa.DateTime(timezone=True)


def upgrade():
    if TABLES.intersection(sa.inspect(op.get_bind()).get_table_names()):
        raise CommandError(
            "this database already has the tables of the application, but no Alembic version. Nothing was changed. "
            "To adopt it, follow README.md, 'Adopt an existing database': make a backup, compare the structure, "
            "then run `alembic stamp 0001`."
        )

    op.create_table(
        "latest_prices",
        sa.Column("nabkade_product_id", sa.String(255), nullable=False),
        sa.Column("torob_product_id", sa.String(255), nullable=False),
        sa.Column("sku", sa.String(50)),
        sa.Column("title", sa.Text()),
        sa.Column("last_fetched_at", TIMESTAMP),
        sa.Column("seller_count", sa.Integer()),
        sa.Column("min_price_rial", sa.BigInteger()),
        sa.Column("max_price_rial", sa.BigInteger()),
        sa.Column("avg_price_rial", sa.BigInteger()),
        sa.Column("median_price_rial", sa.BigInteger()),
        sa.Column("min_price_usd", sa.BigInteger()),
        sa.Column("max_price_usd", sa.BigInteger()),
        sa.Column("avg_price_usd", sa.BigInteger()),
        sa.Column("median_price_usd", sa.BigInteger()),
        sa.Column("competition_score", sa.Integer()),
        sa.Column("updated_at", TIMESTAMP),
        sa.Column("category", sa.Text()),
        sa.PrimaryKeyConstraint("nabkade_product_id", name="latest_prices_pkey"),
    )
    op.create_index("idx_latest_nabkade", "latest_prices", ["nabkade_product_id"])

    op.create_table(
        "market_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("monitor_run_id", sa.Integer(), nullable=False),
        sa.Column("nabkade_product_id", sa.String(255), nullable=False),
        sa.Column("torob_product_id", sa.String(255), nullable=False),
        sa.Column("sku", sa.String(50)),
        sa.Column("title", sa.Text()),
        sa.Column("category", sa.String(255)),
        sa.Column("seller_count", sa.Integer()),
        sa.Column("min_price_rial", sa.BigInteger()),
        sa.Column("max_price_rial", sa.BigInteger()),
        sa.Column("avg_price_rial", sa.BigInteger()),
        sa.Column("median_price_rial", sa.BigInteger()),
        sa.Column("min_price_usd", sa.BigInteger()),
        sa.Column("max_price_usd", sa.BigInteger()),
        sa.Column("avg_price_usd", sa.BigInteger()),
        sa.Column("median_price_usd", sa.BigInteger()),
        sa.Column("competition_score", sa.Integer()),
        sa.Column("price_compression", sa.Numeric(10, 4)),
        sa.Column("price_dispersion", sa.Numeric(10, 4)),
        sa.Column("price_spread", sa.BigInteger()),
        sa.Column("source_method", sa.String(50)),
        sa.Column("total_sellers_raw", sa.Integer()),
        sa.Column("in_stock_count", sa.Integer()),
        sa.Column("fetched_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="market_snapshot_pkey"),
    )
    op.create_index("idx_snapshot_product_time", "market_snapshot", ["torob_product_id", "fetched_at"])
    op.create_index("idx_snapshot_run", "market_snapshot", ["monitor_run_id"])
    op.create_index("ix_market_snapshot_torob_product_id", "market_snapshot", ["torob_product_id"])

    op.create_table(
        "seller_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("market_snapshot_id", sa.Integer(), nullable=False),
        sa.Column("seller_id", sa.String(100), nullable=False),
        sa.Column("seller_name", sa.String(500)),
        sa.Column("price_rial", sa.BigInteger()),
        sa.Column("original_price_rial", sa.BigInteger()),
        sa.Column("has_discount", sa.Boolean()),
        sa.Column("shipping_cost", sa.BigInteger()),
        sa.Column("offer_url", sa.Text()),
        sa.Column("seller_score", sa.Integer()),
        sa.Column("seller_city", sa.String(200)),
        sa.Column("warranty_info", sa.Text()),
        sa.Column("is_promoted", sa.Boolean()),
        sa.Column("is_in_stock", sa.Boolean()),
        sa.Column("extra_info_json", postgresql.JSONB()),
        sa.PrimaryKeyConstraint("id", name="seller_snapshot_pkey"),
        sa.ForeignKeyConstraint(["market_snapshot_id"], ["market_snapshot.id"],
                                name="seller_snapshot_market_snapshot_id_fkey"),
    )
    op.create_index("idx_seller_snapshot_id", "seller_snapshot", ["market_snapshot_id"])
    op.create_index("idx_seller_price", "seller_snapshot", ["market_snapshot_id", "price_rial"])

    op.create_table(
        "monitor_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("started_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", TIMESTAMP),
        sa.Column("products_total", sa.Integer()),
        sa.Column("products_succeeded", sa.Integer()),
        sa.Column("products_failed", sa.Integer()),
        sa.Column("exchange_rate_rial", sa.BigInteger()),
        sa.Column("exchange_rate_source", sa.String(50)),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("status", sa.String(20)),
        sa.PrimaryKeyConstraint("id", name="monitor_runs_pkey"),
    )

    op.create_table(
        "monitor_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("monitor_run_id", sa.Integer(), nullable=False),
        sa.Column("nabkade_product_id", sa.String(255)),
        sa.Column("event", sa.String(50)),
        sa.Column("detail", sa.Text()),
        sa.Column("timestamp", TIMESTAMP, nullable=False),
        sa.PrimaryKeyConstraint("id", name="monitor_log_pkey"),
    )
    op.create_index("idx_monitor_log_run", "monitor_log", ["monitor_run_id"])

    op.create_table(
        "product_status",
        sa.Column("torob_product_id", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("detected_at", TIMESTAMP),
        sa.Column("last_successful_fetch", TIMESTAMP),
        sa.Column("error_detail", sa.Text()),
        sa.PrimaryKeyConstraint("torob_product_id", name="product_status_pkey"),
    )

    op.create_table(
        "proxy_sessions",
        sa.Column("session_id", sa.String(100), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
        sa.Column("last_used", TIMESTAMP),
        sa.Column("request_count", sa.Integer()),
        sa.Column("success_count", sa.Integer()),
        sa.Column("error_490_count", sa.Integer()),
        sa.Column("error_429_count", sa.Integer()),
        sa.Column("error_5xx_count", sa.Integer()),
        sa.Column("timeout_count", sa.Integer()),
        sa.Column("total_latency_ms", sa.BigInteger()),
        sa.Column("is_quarantined", sa.Boolean()),
        sa.Column("quarantine_reason", sa.Text()),
        sa.Column("quarantine_until", TIMESTAMP),
        sa.PrimaryKeyConstraint("session_id", name="proxy_sessions_pkey"),
    )

    op.create_table(
        "watch_list",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nabkade_product_id", sa.String(255), nullable=False),
        sa.Column("nabkade_url", sa.Text()),
        sa.Column("nabkade_title", sa.Text()),
        sa.Column("nabkade_category", sa.String(255)),
        sa.Column("nabkade_brand", sa.String(255)),
        sa.Column("nabkade_price", sa.String(50)),
        sa.Column("canonical_sku", sa.String(50)),
        sa.Column("normalized_category", sa.String(255)),
        sa.Column("preferred_torob_id", sa.String(255)),
        sa.Column("preferred_torob_url", sa.Text()),
        sa.Column("preferred_torob_title", sa.Text()),
        sa.Column("all_torob_ids", sa.Text()),
        sa.Column("match_count", sa.Integer()),
        sa.Column("confidence_score", sa.Numeric(10, 4)),
        sa.Column("confidence_level", sa.String(20)),
        sa.Column("match_method", sa.String(50)),
        sa.Column("status", sa.String(20)),
        sa.Column("review_state", sa.String(30)),
        sa.Column("created_at", TIMESTAMP),
        sa.Column("updated_at", TIMESTAMP),
        sa.PrimaryKeyConstraint("id", name="watch_list_pkey"),
        sa.UniqueConstraint("nabkade_product_id", name="watch_list_nabkade_product_id_key"),
    )
    op.create_index("idx_watchlist_category", "watch_list", ["normalized_category"])

    op.create_table(
        "match_candidates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nabkade_product_id", sa.String(255), nullable=False),
        sa.Column("torob_product_id", sa.String(255), nullable=False),
        sa.Column("score", sa.Numeric(10, 4)),
        sa.Column("signals", sa.Text()),
        sa.Column("match_source", sa.String(50)),
        sa.Column("rank", sa.Integer()),
        sa.Column("created_at", TIMESTAMP),
        sa.PrimaryKeyConstraint("id", name="match_candidates_pkey"),
    )
    op.create_index("idx_candidates_nabkade", "match_candidates", ["nabkade_product_id"])
    op.create_index("idx_candidates_torob", "match_candidates", ["torob_product_id"])

    op.create_table(
        "review_queue",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nabkade_product_id", sa.String(255)),
        sa.Column("nabkade_title", sa.Text()),
        sa.Column("nabkade_url", sa.Text()),
        sa.Column("nabkade_price", sa.String(50)),
        sa.Column("candidate_list", sa.Text()),
        sa.Column("confidence_score", sa.Numeric(10, 4)),
        sa.Column("confidence_level", sa.String(20)),
        sa.Column("review_reason", sa.Text()),
        sa.Column("status", sa.String(20)),
        sa.Column("reviewer", sa.String(100)),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", TIMESTAMP),
        sa.Column("reviewed_at", TIMESTAMP),
        sa.PrimaryKeyConstraint("id", name="review_queue_pkey"),
    )

    op.create_table(
        "matching_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nabkade_product_id", sa.String(255)),
        sa.Column("action", sa.String(50)),
        sa.Column("details", sa.Text()),
        sa.Column("timestamp", TIMESTAMP),
        sa.PrimaryKeyConstraint("id", name="matching_logs_pkey"),
    )
    op.create_index("idx_logs_nabkade", "matching_logs", ["nabkade_product_id"])

    op.create_table(
        "shipments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="draft", nullable=False),
        sa.Column("dollar_rate", sa.Numeric()),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", TIMESTAMP, server_default=sa.func.now()),
        sa.Column("finalized_at", TIMESTAMP),
        sa.PrimaryKeyConstraint("id", name="shipments_pkey"),
        sa.CheckConstraint("status IN ('draft', 'finalized')", name="chk_shipment_status"),
    )
    op.create_index("idx_shipments_status", "shipments", ["status"])

    op.create_table(
        "shipment_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shipment_id", sa.Integer(), nullable=False),
        sa.Column("nabkade_product_id", sa.Text()),
        sa.Column("torob_product_id", sa.Text()),
        sa.Column("sku", sa.Text()),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("unit_purchase_price_usd", sa.Numeric(), nullable=False),
        sa.Column("allocated_cost_usd", sa.Numeric(), server_default=sa.text("0")),
        sa.Column("landed_cost_usd", sa.Numeric(), server_default=sa.text("0")),
        sa.Column("created_at", TIMESTAMP, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name="shipment_items_pkey"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], name="shipment_items_shipment_id_fkey",
                                ondelete="CASCADE"),
        sa.CheckConstraint("quantity > 0", name="shipment_items_quantity_check"),
        sa.CheckConstraint("unit_purchase_price_usd >= 0", name="shipment_items_unit_purchase_price_usd_check"),
    )
    op.create_index("idx_shipment_items_shipment", "shipment_items", ["shipment_id"])

    op.create_table(
        "shipment_costs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shipment_id", sa.Integer(), nullable=False),
        sa.Column("cost_type", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("amount_usd", sa.Numeric(), nullable=False),
        sa.Column("created_at", TIMESTAMP, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name="shipment_costs_pkey"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], name="shipment_costs_shipment_id_fkey",
                                ondelete="CASCADE"),
        sa.CheckConstraint(
            "cost_type IN ('shipping', 'customs', 'insurance', 'warehouse', 'handling', 'other')",
            name="chk_cost_type",
        ),
        sa.CheckConstraint("amount_usd >= 0", name="shipment_costs_amount_usd_check"),
    )
    op.create_index("idx_shipment_costs_shipment", "shipment_costs", ["shipment_id"])


def downgrade():
    raise CommandError("0001 is the baseline: a downgrade below it would drop all tables and their data.")
