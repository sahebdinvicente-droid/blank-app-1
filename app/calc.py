"""Profit-split calculation engine.

Two deal structures are supported today:

brazil_split (Brazil ops team + Abracom Holding):
    revenue -> ops_fee (off the top, to the ops partner, e.g. 20%)
    remainder = revenue - ops_fee
    your_gross   = remainder * user_split_pct
    partner_gross = remainder * partner_split_pct   (e.g. Abracom; pays import tax from this)
    your_net_profit = your_gross - your_unit_cost   (FOB + freight you fronted)

profit_share (Fagner-style):
    gross_profit = revenue - your_unit_cost
    your_net_profit    = gross_profit * user_split_pct
    partner_net_profit = gross_profit * partner_split_pct

On top of either structure, any investor who funded the shipment takes a cut
of *your* net profit, prorated by how much of the shipment's total capital
they contributed:

    investor_share_of_capital = investor_contribution / total_contributions
    investor_amount = your_net_profit * investor_share_of_capital * investor_cut_pct
    your_take_home = your_net_profit - sum(investor_amounts)

If a shipment has no capital contributions on file, none of it is assumed to
be investor-funded and you keep 100% of your_net_profit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from app import queries as q


@dataclass
class InvestorCut:
    investor_id: int
    investor_name: str
    share_of_capital: float
    cut_pct: float
    amount: float


@dataclass
class ProfitBreakdown:
    revenue: float
    unit_cost: float
    structure: str
    ops_fee: float = 0.0
    ops_partner_name: str | None = None
    partner_name: str | None = None
    partner_gross: float = 0.0
    your_gross: float = 0.0
    your_net_profit: float = 0.0
    investor_cuts: list[InvestorCut] = field(default_factory=list)
    your_take_home: float = 0.0

    @property
    def total_investor_amount(self) -> float:
        return sum(c.amount for c in self.investor_cuts)


def allocate_landed_costs(shipment_id: int) -> None:
    """Compute per-unit landed cost for every shipment_product in a shipment
    (FOB unit price + freight/insurance allocated pro-rata by FOB value) and
    write it onto any inventory_units that don't have units yet allocated.
    Freight/insurance are spread across units proportional to each product
    line's share of total FOB value, matching how the cost buildup works in
    the underlying import-cost workbook.
    """
    shipment = q.get_shipment(shipment_id)
    if shipment is None:
        return
    products = q.list_shipment_products(shipment_id)
    if products.empty:
        return

    total_fob = float((products["quantity"] * products["fob_unit_price"]).sum())
    extra_costs = float(shipment["freight_cost"] or 0) + float(shipment["insurance_cost"] or 0)

    for _, prod in products.iterrows():
        line_fob = float(prod["quantity"] * prod["fob_unit_price"])
        share = (line_fob / total_fob) if total_fob else 0
        allocated_extra = extra_costs * share
        per_unit_extra = allocated_extra / prod["quantity"] if prod["quantity"] else 0
        unit_landed_cost = float(prod["fob_unit_price"]) + per_unit_extra

        existing = q.count_units_for_product(int(prod["id"]))
        remaining = int(prod["quantity"]) - existing
        for i in range(remaining):
            seq = existing + i + 1
            unit_code = f"{shipment['reference']}-{prod['model']}-{seq:03d}"
            q.add_inventory_unit(
                shipment_product_id=int(prod["id"]),
                unit_code=unit_code,
                model=str(prod["model"]),
                color=str(prod["color_config"] or ""),
                landed_cost=round(unit_landed_cost, 2),
            )


def compute_sale_profit(sale_row: pd.Series) -> ProfitBreakdown:
    """Given a row from queries.list_sales() (or an equivalent dict with the
    same keys), compute the full profit split for that sale.
    """
    revenue = float(sale_row["sale_price"])
    unit_cost = float(sale_row["landed_cost"])
    shipment_id = int(sale_row["shipment_id"])
    deal_type_id = sale_row["deal_type_id"]

    deal_types = q.list_deal_types()
    deal = None
    if deal_type_id is not None and not pd.isna(deal_type_id):
        matches = deal_types[deal_types["id"] == int(deal_type_id)]
        if not matches.empty:
            deal = matches.iloc[0]

    if deal is None:
        # No deal type assigned: you keep the full margin.
        your_net = revenue - unit_cost
        breakdown = ProfitBreakdown(
            revenue=revenue, unit_cost=unit_cost, structure="none",
            your_gross=your_net, your_net_profit=your_net,
        )
    elif deal["structure"] == "brazil_split":
        ops_fee_pct = float(deal["ops_fee_pct"] or 0) / 100
        user_pct = float(deal["user_split_pct"]) / 100
        partner_pct = float(deal["partner_split_pct"]) / 100

        ops_fee = revenue * ops_fee_pct
        remainder = revenue - ops_fee
        your_gross = remainder * user_pct
        partner_gross = remainder * partner_pct
        your_net = your_gross - unit_cost

        breakdown = ProfitBreakdown(
            revenue=revenue, unit_cost=unit_cost, structure="brazil_split",
            ops_fee=ops_fee, ops_partner_name=deal["ops_partner_name"],
            partner_name=deal["partner_name"], partner_gross=partner_gross,
            your_gross=your_gross, your_net_profit=your_net,
        )
    elif deal["structure"] == "profit_share":
        user_pct = float(deal["user_split_pct"]) / 100
        partner_pct = float(deal["partner_split_pct"]) / 100

        gross_profit = revenue - unit_cost
        your_net = gross_profit * user_pct
        partner_net = gross_profit * partner_pct

        breakdown = ProfitBreakdown(
            revenue=revenue, unit_cost=unit_cost, structure="profit_share",
            partner_name=deal["partner_name"], partner_gross=partner_net,
            your_gross=your_net, your_net_profit=your_net,
        )
    else:
        your_net = revenue - unit_cost
        breakdown = ProfitBreakdown(
            revenue=revenue, unit_cost=unit_cost, structure="unknown",
            your_gross=your_net, your_net_profit=your_net,
        )

    # Apply investor cuts, prorated by capital contributed to this shipment.
    contributions = q.list_capital_contributions(shipment_id)
    if not contributions.empty:
        total_capital = float(contributions["amount"].sum())
        for _, c in contributions.iterrows():
            share = float(c["amount"]) / total_capital if total_capital else 0
            cut_pct = c["cut_pct"]
            cut_pct = float(cut_pct) if cut_pct is not None and not pd.isna(cut_pct) else float(c["default_cut_pct"])
            amount = breakdown.your_net_profit * share * (cut_pct / 100)
            breakdown.investor_cuts.append(
                InvestorCut(
                    investor_id=int(c["investor_id"]),
                    investor_name=str(c["investor_name"]),
                    share_of_capital=share,
                    cut_pct=cut_pct,
                    amount=amount,
                )
            )

    breakdown.your_take_home = breakdown.your_net_profit - breakdown.total_investor_amount
    return breakdown


def profit_table_for_sales(sales: pd.DataFrame) -> pd.DataFrame:
    """Vectorized-ish helper: build a flat profit summary table for a sales dataframe."""
    rows = []
    for _, sale in sales.iterrows():
        bd = compute_sale_profit(sale)
        rows.append({
            "sale_id": sale["id"],
            "unit_code": sale["unit_code"],
            "shipment_reference": sale["shipment_reference"],
            "model": sale["model"],
            "sale_date": sale["sale_date"],
            "channel": sale["channel"],
            "revenue": bd.revenue,
            "unit_cost": bd.unit_cost,
            "ops_fee": bd.ops_fee,
            "partner_name": bd.partner_name,
            "partner_gross": bd.partner_gross,
            "your_net_profit": bd.your_net_profit,
            "investor_cut_total": bd.total_investor_amount,
            "your_take_home": bd.your_take_home,
        })
    return pd.DataFrame(rows)
