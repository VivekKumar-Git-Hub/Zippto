-- ============================================================================
-- Zippto Night Owl Analytics - PostgreSQL Relational Schema
-- Separates raw ingestion layer (raw_*) from cleaned analytical layer (clean_*)
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;

-- ----------------------------
-- RAW LAYER (Preserved as-is)
-- ----------------------------
CREATE TABLE IF NOT EXISTS raw.orders (
    order_id          TEXT,
    customer_id       TEXT,
    store_id          TEXT,
    rider_id          TEXT,
    city              TEXT,
    created_at        TEXT,
    source_system     TEXT,
    status            TEXT,
    gmv               NUMERIC(12, 2),
    discount          NUMERIC(12, 2),
    delivery_fee      NUMERIC(12, 2),
    promo_code        TEXT,
    promised_minutes  INTEGER,
    delivered_minutes NUMERIC(6, 2),
    is_test           BOOLEAN,
    ingested_at       TIMESTAMPTZ DEFAULT NOW()
);

-- ----------------------------
-- DIMENSION TABLES
-- ----------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_stores (
    store_id       TEXT PRIMARY KEY,
    city           TEXT NOT NULL,
    night_enabled  BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_riders (
    rider_id  TEXT PRIMARY KEY,
    city      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_customers (
    customer_id  TEXT PRIMARY KEY,
    city         TEXT NOT NULL,
    signup_date  DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_experiment_assignment (
    customer_id       TEXT PRIMARY KEY REFERENCES analytics.dim_customers(customer_id),
    experiment_group  TEXT NOT NULL CHECK (experiment_group IN ('free_delivery', 'control')),
    assigned_at       DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_rider_cost_by_hour (
    hour                  SMALLINT PRIMARY KEY CHECK (hour BETWEEN 0 AND 23),
    rider_cost_per_order  NUMERIC(8, 2) NOT NULL
);

-- ----------------------------
-- CLEANED FACT TABLES
-- ----------------------------
CREATE TABLE IF NOT EXISTS analytics.clean_orders_delivered (
    order_id                TEXT PRIMARY KEY,
    customer_id             TEXT NOT NULL REFERENCES analytics.dim_customers(customer_id),
    store_id                TEXT NOT NULL REFERENCES analytics.dim_stores(store_id),
    rider_id                TEXT NOT NULL REFERENCES analytics.dim_riders(rider_id),
    city_raw                TEXT NOT NULL,
    city_clean              TEXT NOT NULL,
    created_at_raw          TEXT NOT NULL,
    created_at_ist          TIMESTAMP NOT NULL,
    source_system           TEXT NOT NULL CHECK (source_system IN ('app', 'legacy_pos')),
    is_utc                  BOOLEAN NOT NULL,
    gmv                     NUMERIC(12, 2) NOT NULL,
    discount                NUMERIC(12, 2) NOT NULL,
    delivery_fee            NUMERIC(12, 2) NOT NULL,
    promo_code              TEXT NOT NULL,
    promised_minutes        INTEGER NOT NULL,
    delivered_minutes       NUMERIC(6, 2) NOT NULL,
    refund_amount           NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    is_refunded             BOOLEAN NOT NULL DEFAULT FALSE,
    net_gmv                 NUMERIC(12, 2) NOT NULL,
    hour_ist                SMALLINT NOT NULL CHECK (hour_ist BETWEEN 0 AND 23),
    hour_band               TEXT NOT NULL,
    order_date_ist          DATE NOT NULL,
    day_of_week             TEXT NOT NULL,
    is_weekend              BOOLEAN NOT NULL,
    is_night                BOOLEAN NOT NULL,
    since_launch            BOOLEAN NOT NULL,
    week_num                SMALLINT NOT NULL,
    is_on_time              BOOLEAN NOT NULL,
    night_enabled           BOOLEAN NOT NULL,
    experiment_group        TEXT NOT NULL CHECK (experiment_group IN ('free_delivery', 'control')),
    rider_cost_per_order    NUMERIC(8, 2) NOT NULL,
    packaging_cost          NUMERIC(8, 2) NOT NULL,
    night_store_cost_alloc  NUMERIC(10, 4) NOT NULL DEFAULT 0.00,
    gross_margin_rev        NUMERIC(12, 4) NOT NULL,
    net_revenue             NUMERIC(12, 4) NOT NULL,
    contribution_margin     NUMERIC(12, 4) NOT NULL,
    cm_before_store_cost    NUMERIC(12, 4) NOT NULL,
    cm_refund_gm_adj        NUMERIC(12, 4) NOT NULL,
    cm_refund_full_adj      NUMERIC(12, 4) NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.clean_orders_refunds (
    refund_order_id  TEXT PRIMARY KEY,
    orig_order_id    TEXT NOT NULL REFERENCES analytics.clean_orders_delivered(order_id),
    customer_id      TEXT NOT NULL REFERENCES analytics.dim_customers(customer_id),
    store_id         TEXT NOT NULL REFERENCES analytics.dim_stores(store_id),
    city_clean       TEXT NOT NULL,
    created_at_raw   TEXT NOT NULL,
    created_at_ist   TIMESTAMP NOT NULL,
    source_system    TEXT NOT NULL,
    is_utc           BOOLEAN NOT NULL,
    gmv_negative     NUMERIC(12, 2) NOT NULL,
    refund_amount    NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.clean_orders_cancelled (
    order_id        TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES analytics.dim_customers(customer_id),
    store_id        TEXT NOT NULL REFERENCES analytics.dim_stores(store_id),
    rider_id        TEXT NOT NULL REFERENCES analytics.dim_riders(rider_id),
    city_clean      TEXT NOT NULL,
    created_at_raw  TEXT NOT NULL,
    created_at_ist  TIMESTAMP NOT NULL,
    source_system   TEXT NOT NULL,
    is_utc          BOOLEAN NOT NULL,
    gmv             NUMERIC(12, 2) NOT NULL,
    discount        NUMERIC(12, 2) NOT NULL,
    delivery_fee    NUMERIC(12, 2) NOT NULL
);

-- Includes ALL night-enabled store-nights (even zero-order store-nights)
CREATE TABLE IF NOT EXISTS analytics.clean_store_nights (
    store_id              TEXT NOT NULL REFERENCES analytics.dim_stores(store_id),
    city                  TEXT NOT NULL,
    order_date_ist        DATE NOT NULL,
    week_num              SMALLINT NOT NULL,
    night_orders          INTEGER NOT NULL DEFAULT 0,
    is_zero_order         BOOLEAN NOT NULL DEFAULT FALSE,
    gmv                   NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    discount              NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    delivery_fee          NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    refund_amount         NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    rider_cost            NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    packaging_cost        NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    fixed_store_cost      NUMERIC(10, 2) NOT NULL DEFAULT 2300.00,
    net_revenue_exact     NUMERIC(12, 4) NOT NULL DEFAULT 0.00,
    cm_before_store_cost  NUMERIC(12, 4) NOT NULL DEFAULT 0.00,
    contribution_margin   NUMERIC(12, 4) NOT NULL,
    PRIMARY KEY (store_id, order_date_ist)
);

-- ----------------------------
-- ANALYTICAL INDEXES
-- ----------------------------
CREATE INDEX IF NOT EXISTS idx_deliv_launch_night ON analytics.clean_orders_delivered(since_launch, is_night);
CREATE INDEX IF NOT EXISTS idx_deliv_city ON analytics.clean_orders_delivered(city_clean);
CREATE INDEX IF NOT EXISTS idx_deliv_week ON analytics.clean_orders_delivered(week_num);
CREATE INDEX IF NOT EXISTS idx_deliv_hour_band ON analytics.clean_orders_delivered(hour_band);
CREATE INDEX IF NOT EXISTS idx_deliv_exp ON analytics.clean_orders_delivered(experiment_group);
CREATE INDEX IF NOT EXISTS idx_deliv_customer ON analytics.clean_orders_delivered(customer_id);
CREATE INDEX IF NOT EXISTS idx_deliv_store_date ON analytics.clean_orders_delivered(store_id, order_date_ist);
CREATE INDEX IF NOT EXISTS idx_sn_city_week ON analytics.clean_store_nights(city, week_num);
CREATE INDEX IF NOT EXISTS idx_raw_order_id ON raw.orders(order_id);
CREATE INDEX IF NOT EXISTS idx_raw_source ON raw.orders(source_system);

-- Convenience view so read-only queries against analytics schema can audit raw_orders
CREATE OR REPLACE VIEW analytics.raw_orders AS
SELECT * FROM raw.orders;

-- Read-only role for Ask the Data / BI tools
-- CREATE ROLE zippto_readonly LOGIN PASSWORD 'CHANGE_ME';
-- GRANT USAGE ON SCHEMA analytics TO zippto_readonly;
-- GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO zippto_readonly;
