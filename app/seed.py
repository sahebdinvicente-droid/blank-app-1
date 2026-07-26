"""One-time seed data: your known partners/investors/deal types, plus one real
example shipment built from the VELO-260713 proforma invoice and import-cost
workbook you provided. All amounts are in USD unless noted. Everything here
is editable in the app afterwards -- nothing is hardcoded into the logic.
"""

from __future__ import annotations

from app import calc, queries as q
from app.db import get_connection


def _is_empty(table: str) -> bool:
    conn = get_connection()
    try:
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return n == 0
    finally:
        conn.close()


def seed_if_empty() -> None:
    if not _is_empty("partners"):
        return  # already seeded

    # --- partners -----------------------------------------------------
    abracom_id = q.add_partner(
        "Abracom Holding", "holding",
        "Splits the remaining 80% of revenue with you on Brazil deals; pays import tax from its share.",
    )
    brazil_ops_id = q.add_partner(
        "Brazil Ops Team", "ops_partner",
        "Local partners handling warehousing/operations in Brazil; takes 20% off the top.",
    )
    fagner_id = q.add_partner(
        "Fagner", "reseller",
        "Sells the bikes on his side; profit split 50/50 with you.",
    )

    # --- investors ------------------------------------------------------
    q.add_investor("Mr. Zheng", 40.0, "", "Capital investor; takes 40% of your share on deals he funds.")
    q.add_investor("Six Creation", 40.0, "", "Investing company; takes 40% of your share on deals it funds.")

    # --- deal types -------------------------------------------------------
    brazil_deal_id = q.add_deal_type(
        name="Brazil / Abracom",
        structure="brazil_split",
        ops_fee_pct=20.0,
        user_split_pct=50.0,
        partner_split_pct=50.0,
        partner_id=abracom_id,
        ops_partner_id=brazil_ops_id,
        notes=(
            "Revenue -> 20% off top to Brazil ops team -> remaining 80% split "
            "50/50 between you and Abracom. Abracom pays import tax from its share. "
            "Adjust user_split_pct/partner_split_pct if your actual split with "
            "Abracom isn't 50/50."
        ),
    )
    q.add_deal_type(
        name="Fagner Resale",
        structure="profit_share",
        ops_fee_pct=0.0,
        user_split_pct=50.0,
        partner_split_pct=50.0,
        partner_id=fagner_id,
        ops_partner_id=None,
        notes="You buy + ship, Fagner sells; profit (sale price - your cost) split 50/50.",
    )

    # --- example shipment, from VELO-260713 invoice + import-cost workbook --
    shipment_id = q.add_shipment(
        reference="VELO-260713",
        order_date="2026-07-13",
        eta_date="2026-08-02",
        origin="Hangzhou, China",
        destination="Belem, Brazil",
        deal_type_id=brazil_deal_id,
        fx_rate=5.11,
        freight_cost=4200.0,
        insurance_cost=120.15,
        status="ordered",
        notes=(
            "Seeded from your Velo Trade Supply Chain proforma invoice "
            "(VELO-260713) and import-cost workbook. Deal type defaulted to "
            "Brazil / Abracom -- change it if this particular container is "
            "actually a Fagner deal, and add capital_contributions if an "
            "investor funded it."
        ),
    )

    q.add_shipment_product(shipment_id, "TANK", "30 Black / 11 Gray / 11 Blue", 52, 465.0)
    q.add_shipment_product(shipment_id, "FS", "8 Red / 8 Blue / 6 White", 22, 365.0)

    # Informational cost ledger from the workbook (Brazilian import taxes +
    # operational expenses, paid by Abracom per the deal structure -- these
    # do NOT reduce your own landed cost, only Abracom's share).
    tax_lines = [
        ("Imposto de Importacao (II)", 6575.43),
        ("IPI", 15086.95),
        ("PIS", 767.13),
        ("COFINS", 3525.16),
        ("Taxa Siscomex", 30.18),
    ]
    for desc, amt in tax_lines:
        q.add_shipment_cost(shipment_id, "import_tax", desc, amt, "Abracom Holding")

    ops_lines = [
        ("AFRMM", 370.87),
        ("THC / Capatazia", 185.91),
        ("Taxas de destino - agente de cargas", 645.79),
        ("Armazenagem", 880.63),
        ("Taxa cambial trading", 117.42),
        ("Honorario despachante", 317.22),
        ("Taxa de expediente", 97.85),
        ("S.D.A.", 182.97),
        ("Frete entrega", 978.47),
        ("Averbacao de seguro", 111.46),
        ("Gestao operacional - trading", 352.25),
    ]
    for desc, amt in ops_lines:
        q.add_shipment_cost(shipment_id, "operational", desc, amt, "Abracom Holding")

    credit_lines = [
        ("Credito de IPI", -15086.95),
        ("Credito de PIS", -767.13),
        ("Credito de COFINS", -3525.16),
    ]
    for desc, amt in credit_lines:
        q.add_shipment_cost(shipment_id, "credit", desc, amt, "Abracom Holding")

    # Generate the individual inventory units (74 bikes) with landed cost.
    calc.allocate_landed_costs(shipment_id)
