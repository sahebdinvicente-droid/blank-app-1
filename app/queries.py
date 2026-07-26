"""Thin data-access helpers shared by every page. Keeps SQL out of the UI code."""

from __future__ import annotations

import pandas as pd

from app.db import get_connection


def df(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def run(sql: str, params: tuple = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE, return the new/affected row id."""
    conn = get_connection()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# ---------------------------------------------------------------- partners --

def list_partners() -> pd.DataFrame:
    return df("SELECT * FROM partners ORDER BY name")


def add_partner(name: str, role: str, notes: str) -> int:
    return run(
        "INSERT INTO partners (name, role, notes) VALUES (?, ?, ?)",
        (name, role, notes),
    )


# --------------------------------------------------------------- investors --

def list_investors() -> pd.DataFrame:
    return df("SELECT * FROM investors ORDER BY name")


def add_investor(name: str, default_cut_pct: float, contact: str, notes: str) -> int:
    return run(
        "INSERT INTO investors (name, default_cut_pct, contact, notes) VALUES (?, ?, ?, ?)",
        (name, default_cut_pct, contact, notes),
    )


# -------------------------------------------------------------- deal types --

def list_deal_types() -> pd.DataFrame:
    return df(
        """
        SELECT dt.*, p.name AS partner_name, op.name AS ops_partner_name
        FROM deal_types dt
        LEFT JOIN partners p ON p.id = dt.partner_id
        LEFT JOIN partners op ON op.id = dt.ops_partner_id
        ORDER BY dt.name
        """
    )


def add_deal_type(
    name: str,
    structure: str,
    ops_fee_pct: float,
    user_split_pct: float,
    partner_split_pct: float,
    partner_id: int | None,
    ops_partner_id: int | None,
    notes: str,
) -> int:
    return run(
        """
        INSERT INTO deal_types
            (name, structure, ops_fee_pct, user_split_pct, partner_split_pct,
             partner_id, ops_partner_id, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name, structure, ops_fee_pct, user_split_pct, partner_split_pct,
         partner_id, ops_partner_id, notes),
    )


# -------------------------------------------------------------- shipments --

def list_shipments() -> pd.DataFrame:
    return df(
        """
        SELECT s.*, dt.name AS deal_type_name, dt.structure
        FROM shipments s
        LEFT JOIN deal_types dt ON dt.id = s.deal_type_id
        ORDER BY s.order_date DESC, s.id DESC
        """
    )


def get_shipment(shipment_id: int) -> pd.Series | None:
    rows = df("SELECT * FROM shipments WHERE id = ?", (shipment_id,))
    return rows.iloc[0] if not rows.empty else None


def add_shipment(
    reference: str,
    order_date: str,
    eta_date: str,
    origin: str,
    destination: str,
    deal_type_id: int | None,
    fx_rate: float | None,
    freight_cost: float,
    insurance_cost: float,
    status: str,
    notes: str,
) -> int:
    return run(
        """
        INSERT INTO shipments
            (reference, order_date, eta_date, origin, destination, deal_type_id,
             fx_rate, freight_cost, insurance_cost, status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (reference, order_date, eta_date, origin, destination, deal_type_id,
         fx_rate, freight_cost, insurance_cost, status, notes),
    )


def update_shipment_status(shipment_id: int, status: str) -> None:
    run("UPDATE shipments SET status = ? WHERE id = ?", (status, shipment_id))


# --------------------------------------------------------- shipment costs --

def list_shipment_costs(shipment_id: int) -> pd.DataFrame:
    return df(
        "SELECT * FROM shipment_costs WHERE shipment_id = ? ORDER BY category, id",
        (shipment_id,),
    )


def add_shipment_cost(shipment_id: int, category: str, description: str, amount: float, paid_by: str) -> int:
    return run(
        """
        INSERT INTO shipment_costs (shipment_id, category, description, amount, paid_by)
        VALUES (?, ?, ?, ?, ?)
        """,
        (shipment_id, category, description, amount, paid_by),
    )


def delete_shipment_cost(cost_id: int) -> None:
    run("DELETE FROM shipment_costs WHERE id = ?", (cost_id,))


# ------------------------------------------------------- shipment products --

def list_shipment_products(shipment_id: int) -> pd.DataFrame:
    return df(
        "SELECT * FROM shipment_products WHERE shipment_id = ? ORDER BY id",
        (shipment_id,),
    )


def add_shipment_product(shipment_id: int, model: str, color_config: str, quantity: int, fob_unit_price: float) -> int:
    return run(
        """
        INSERT INTO shipment_products (shipment_id, model, color_config, quantity, fob_unit_price)
        VALUES (?, ?, ?, ?, ?)
        """,
        (shipment_id, model, color_config, quantity, fob_unit_price),
    )


# -------------------------------------------------------- inventory units --

def list_inventory_units(shipment_id: int | None = None, status: str | None = None) -> pd.DataFrame:
    sql = """
        SELECT iu.*, sp.shipment_id, s.reference AS shipment_reference, s.deal_type_id
        FROM inventory_units iu
        JOIN shipment_products sp ON sp.id = iu.shipment_product_id
        JOIN shipments s ON s.id = sp.shipment_id
        WHERE 1=1
    """
    params: list = []
    if shipment_id is not None:
        sql += " AND s.id = ?"
        params.append(shipment_id)
    if status is not None:
        sql += " AND iu.status = ?"
        params.append(status)
    sql += " ORDER BY iu.unit_code"
    return df(sql, tuple(params))


def add_inventory_unit(shipment_product_id: int, unit_code: str, model: str, color: str, landed_cost: float) -> int:
    return run(
        """
        INSERT INTO inventory_units (shipment_product_id, unit_code, model, color, landed_cost, status)
        VALUES (?, ?, ?, ?, ?, 'in_stock')
        """,
        (shipment_product_id, unit_code, model, color, landed_cost),
    )


def count_units_for_product(shipment_product_id: int) -> int:
    result = df(
        "SELECT COUNT(*) AS n FROM inventory_units WHERE shipment_product_id = ?",
        (shipment_product_id,),
    )
    return int(result.iloc[0]["n"])


def update_unit_status(unit_id: int, status: str) -> None:
    run("UPDATE inventory_units SET status = ? WHERE id = ?", (status, unit_id))


# ---------------------------------------------------- capital contributions --

def list_capital_contributions(shipment_id: int | None = None) -> pd.DataFrame:
    sql = """
        SELECT cc.*, i.name AS investor_name, i.default_cut_pct, s.reference AS shipment_reference
        FROM capital_contributions cc
        JOIN investors i ON i.id = cc.investor_id
        JOIN shipments s ON s.id = cc.shipment_id
        WHERE 1=1
    """
    params: list = []
    if shipment_id is not None:
        sql += " AND cc.shipment_id = ?"
        params.append(shipment_id)
    sql += " ORDER BY cc.id"
    return df(sql, tuple(params))


def add_capital_contribution(
    shipment_id: int, investor_id: int, amount: float, contributed_date: str,
    cut_pct: float | None, notes: str,
) -> int:
    return run(
        """
        INSERT INTO capital_contributions (shipment_id, investor_id, amount, contributed_date, cut_pct, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (shipment_id, investor_id, amount, contributed_date, cut_pct, notes),
    )


# ------------------------------------------------------------------ sales --

def list_sales() -> pd.DataFrame:
    return df(
        """
        SELECT sa.*, iu.unit_code, iu.model, iu.color, iu.landed_cost, iu.shipment_product_id,
               sp.shipment_id, s.reference AS shipment_reference, s.deal_type_id
        FROM sales sa
        JOIN inventory_units iu ON iu.id = sa.inventory_unit_id
        JOIN shipment_products sp ON sp.id = iu.shipment_product_id
        JOIN shipments s ON s.id = sp.shipment_id
        ORDER BY sa.sale_date DESC, sa.id DESC
        """
    )


def add_sale(inventory_unit_id: int, sale_date: str, sale_price: float, channel: str, buyer: str, payment_status: str, notes: str) -> int:
    sale_id = run(
        """
        INSERT INTO sales (inventory_unit_id, sale_date, sale_price, channel, buyer, payment_status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (inventory_unit_id, sale_date, sale_price, channel, buyer, payment_status, notes),
    )
    update_unit_status(inventory_unit_id, "sold")
    return sale_id
