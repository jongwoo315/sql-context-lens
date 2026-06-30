from __future__ import annotations

from .models import EvalCase, ForeignKey, SchemaGraph, SchemaTable

SCHEMA = SchemaGraph(
    domain="delivery-commerce analytics",
    tenant_guardrail="Always scope generated SQL with tenant_id = :tenant_id unless the user explicitly asks for a cross-tenant view.",
    time_columns=["ordered_at", "paid_at", "session_started_at", "delivered_at", "created_at"],
    tables=[
        SchemaTable(
            name="users",
            description="Customer profile and lifecycle state",
            synonyms=["customer", "member", "user", "buyer"],
            columns=["id", "tenant_id", "region_id", "signup_at", "last_active_at", "lifecycle_stage"],
            foreign_keys=[ForeignKey(source_column="region_id", target_table="regions", target_column="id")],
        ),
        SchemaTable(
            name="orders",
            description="Order header with customer, merchant, delivery, and lifecycle timestamps",
            synonyms=["order", "purchase", "checkout", "basket"],
            columns=["id", "tenant_id", "user_id", "region_id", "merchant_id", "ordered_at", "delivered_at", "status", "total_amount"],
            foreign_keys=[
                ForeignKey(source_column="user_id", target_table="users", target_column="id"),
                ForeignKey(source_column="region_id", target_table="regions", target_column="id"),
                ForeignKey(source_column="merchant_id", target_table="merchants", target_column="id"),
            ],
        ),
        SchemaTable(
            name="order_items",
            description="Line items for each order",
            synonyms=["item", "sku", "line item", "product line"],
            columns=["id", "order_id", "product_id", "quantity", "item_amount"],
            foreign_keys=[
                ForeignKey(source_column="order_id", target_table="orders", target_column="id"),
                ForeignKey(source_column="product_id", target_table="products", target_column="id"),
            ],
        ),
        SchemaTable(
            name="payments",
            description="Payment attempts, paid amounts, and payment outcome",
            synonyms=["payment", "paid", "revenue", "refund", "charge"],
            columns=["id", "order_id", "tenant_id", "paid_at", "amount", "status", "method"],
            foreign_keys=[ForeignKey(source_column="order_id", target_table="orders", target_column="id")],
        ),
        SchemaTable(
            name="products",
            description="Product catalog with category metadata",
            synonyms=["product", "menu", "sku", "item"],
            columns=["id", "tenant_id", "merchant_id", "category_id", "name", "price", "is_active"],
            foreign_keys=[
                ForeignKey(source_column="merchant_id", target_table="merchants", target_column="id"),
                ForeignKey(source_column="category_id", target_table="categories", target_column="id"),
            ],
        ),
        SchemaTable(
            name="sessions",
            description="App sessions and engagement events",
            synonyms=["session", "active user", "engagement", "visit"],
            columns=["id", "tenant_id", "user_id", "session_started_at", "device_type", "campaign_id"],
            foreign_keys=[
                ForeignKey(source_column="user_id", target_table="users", target_column="id"),
                ForeignKey(source_column="campaign_id", target_table="campaigns", target_column="id"),
            ],
        ),
        SchemaTable(
            name="campaigns",
            description="Marketing campaign metadata for attribution",
            synonyms=["campaign", "marketing", "promotion", "attribution"],
            columns=["id", "tenant_id", "name", "channel", "started_at", "ended_at"],
        ),
        SchemaTable(
            name="regions",
            description="Delivery region reference data",
            synonyms=["region", "city", "district", "area"],
            columns=["id", "tenant_id", "name", "city_tier"],
        ),
        SchemaTable(
            name="merchants",
            description="Merchant dimension with cuisine and rating",
            synonyms=["merchant", "store", "restaurant", "vendor"],
            columns=["id", "tenant_id", "name", "cuisine_type", "rating_band"],
        ),
        SchemaTable(
            name="categories",
            description="Product category taxonomy",
            synonyms=["category", "taxonomy", "segment"],
            columns=["id", "name", "parent_category_id"],
        ),
    ],
)

EVAL_CASES = [
    EvalCase(
        name="monthly revenue by region",
        question="Show monthly paid revenue by region for the last 12 months",
        expected_tables=["orders", "payments", "regions"],
        expected_sql_fragments=["sum(payments.amount)", "date_trunc('month'", "regions.name"],
    ),
    EvalCase(
        name="top products",
        question="Which products drove the most revenue last quarter?",
        expected_tables=["order_items", "products", "orders"],
        expected_sql_fragments=["join order_items", "join products", "sum(order_items.item_amount)"],
    ),
    EvalCase(
        name="payment failure rate",
        question="What is the weekly payment failure rate?",
        expected_tables=["payments", "orders"],
        expected_sql_fragments=["status = 'failed'", "count(*)", "date_trunc('week'"],
    ),
    EvalCase(
        name="active users by campaign",
        question="Give me weekly active users by campaign channel",
        expected_tables=["sessions", "campaigns", "users"],
        expected_sql_fragments=["count(distinct sessions.user_id)", "campaigns.channel", "date_trunc('week'"],
    ),
]
