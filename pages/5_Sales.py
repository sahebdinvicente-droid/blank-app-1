import pandas as pd
import streamlit as st

from app.bootstrap import bootstrap
from app import calc, queries as q

st.set_page_config(page_title="Sales", page_icon="💰", layout="wide")
bootstrap()

st.title("💰 Sales")

available = q.list_inventory_units(status="in_stock")

st.subheader("Record a sale")
if available.empty:
    st.info("No in-stock units available to sell.")
else:
    unit_options = {
        f"{row['unit_code']} ({row['model']}, cost ${row['landed_cost']:,.2f})": row["id"]
        for _, row in available.iterrows()
    }
    unit_label = st.selectbox("Unit sold", list(unit_options.keys()))
    unit_id = unit_options[unit_label]
    unit_row = available[available["id"] == unit_id].iloc[0]

    c1, c2, c3 = st.columns(3)
    sale_date = c1.date_input("Sale date")
    sale_price = c2.number_input("Sale price (USD)", min_value=0.0, value=0.0, step=50.0)
    channel = c3.selectbox("Channel", ["retail", "wholesale"])
    c4, c5 = st.columns(2)
    buyer = c4.text_input("Buyer")
    payment_status = c5.selectbox("Payment status", ["paid", "partial", "pending"])
    notes = st.text_input("Notes", "")

    if sale_price > 0:
        preview_row = pd.Series({
            **unit_row.to_dict(),
            "sale_price": sale_price,
        })
        breakdown = calc.compute_sale_profit(preview_row)
        st.markdown("**Profit preview**")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Revenue", f"${breakdown.revenue:,.2f}")
        p2.metric("Your unit cost", f"${breakdown.unit_cost:,.2f}")
        p3.metric("Your net profit", f"${breakdown.your_net_profit:,.2f}")
        p4.metric("Your take-home (after investors)", f"${breakdown.your_take_home:,.2f}")
        if breakdown.structure == "brazil_split":
            st.caption(
                f"Ops fee (off top): ${breakdown.ops_fee:,.2f} -> "
                f"{breakdown.partner_name}: ${breakdown.partner_gross:,.2f} -> "
                f"You: ${breakdown.your_gross:,.2f} - unit cost = ${breakdown.your_net_profit:,.2f}"
            )
        elif breakdown.structure == "profit_share":
            st.caption(
                f"Gross profit ${breakdown.revenue - breakdown.unit_cost:,.2f} split with "
                f"{breakdown.partner_name}: they get ${breakdown.partner_gross:,.2f}, you get ${breakdown.your_gross:,.2f}"
            )
        if breakdown.investor_cuts:
            for cut in breakdown.investor_cuts:
                st.caption(
                    f"Investor {cut.investor_name}: {cut.share_of_capital:.0%} of capital x "
                    f"{cut.cut_pct:.0f}% cut = ${cut.amount:,.2f}"
                )

    if st.button("Record sale", type="primary", disabled=sale_price <= 0):
        q.add_sale(unit_id, str(sale_date), sale_price, channel, buyer, payment_status, notes)
        st.success(f"Recorded sale of {unit_row['unit_code']} for ${sale_price:,.2f}.")
        st.rerun()

st.divider()
st.subheader("Sales history")
sales = q.list_sales()
if sales.empty:
    st.caption("No sales recorded yet.")
else:
    profit_table = calc.profit_table_for_sales(sales)
    st.dataframe(
        profit_table[[
            "sale_date", "unit_code", "shipment_reference", "model", "channel",
            "revenue", "unit_cost", "ops_fee", "partner_name", "partner_gross",
            "your_net_profit", "investor_cut_total", "your_take_home",
        ]],
        use_container_width=True, hide_index=True,
    )
    st.metric("Total take-home across all sales", f"${profit_table['your_take_home'].sum():,.2f}")
