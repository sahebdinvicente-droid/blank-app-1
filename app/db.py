"""SQLite schema, connection helper, and seed data for the e-bike trading app."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ebike_trading.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    role TEXT,              -- e.g. 'ops_partner', 'holding', 'reseller'
    notes TEXT
);

CREATE TABLE IF NOT EXISTS investors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    default_cut_pct REAL NOT NULL DEFAULT 40.0,  -- % of trader's own share this investor takes
    contact TEXT,
    notes TEXT
);

-- Reusable split-rule templates applied to shipments
CREATE TABLE IF NOT EXISTS deal_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    structure TEXT NOT NULL,       -- 'brazil_split' | 'profit_share'
    ops_fee_pct REAL DEFAULT 0,    -- brazil_split: % of revenue taken off top before split
    user_split_pct REAL NOT NULL,  -- your % of the remainder (brazil_split) or of profit (profit_share)
    partner_split_pct REAL NOT NULL,
    partner_id INTEGER REFERENCES partners(id),      -- counterparty splitting with you (Abracom / Fagner)
    ops_partner_id INTEGER REFERENCES partners(id),  -- who takes the off-the-top ops fee (nullable)
    notes TEXT
);

CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,   -- e.g. 'VELO-260713'
    order_date TEXT,
    eta_date TEXT,
    origin TEXT,
    destination TEXT,
    deal_type_id INTEGER REFERENCES deal_types(id),
    fx_rate REAL,                     -- e.g. USD->BRL, optional/informational
    freight_cost REAL NOT NULL DEFAULT 0,
    insurance_cost REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ordered',  -- ordered/in_transit/received/closed
    notes TEXT
);

-- Flexible extra cost line items: import tax, operational fees, tax credits, etc.
CREATE TABLE IF NOT EXISTS shipment_costs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    category TEXT NOT NULL,   -- 'import_tax' | 'operational' | 'credit' | 'other'
    description TEXT NOT NULL,
    amount REAL NOT NULL,     -- negative for credits
    paid_by TEXT              -- free text: 'me', 'Abracom', 'Fagner', ...
);

-- Product/SKU lines within a shipment (matches invoice lines)
CREATE TABLE IF NOT EXISTS shipment_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    color_config TEXT,
    quantity INTEGER NOT NULL,
    fob_unit_price REAL NOT NULL
);

-- Individual bike inventory units generated from shipment_products
CREATE TABLE IF NOT EXISTS inventory_units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_product_id INTEGER NOT NULL REFERENCES shipment_products(id) ON DELETE CASCADE,
    unit_code TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL,
    color TEXT,
    landed_cost REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'in_stock',  -- in_stock/reserved/sold/lost
    location TEXT
);

-- Investor capital funding a specific shipment
CREATE TABLE IF NOT EXISTS capital_contributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    investor_id INTEGER NOT NULL REFERENCES investors(id),
    amount REAL NOT NULL,
    contributed_date TEXT,
    cut_pct REAL,   -- override of investor's default_cut_pct for this shipment; NULL = use default
    notes TEXT
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inventory_unit_id INTEGER NOT NULL UNIQUE REFERENCES inventory_units(id),
    sale_date TEXT NOT NULL,
    sale_price REAL NOT NULL,
    channel TEXT NOT NULL DEFAULT 'retail',  -- 'wholesale' | 'retail'
    buyer TEXT,
    payment_status TEXT NOT NULL DEFAULT 'paid',
    notes TEXT
);
"""


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
