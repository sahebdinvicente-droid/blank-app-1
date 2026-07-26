import pandas as pd
import streamlit as st

from app.bootstrap import bootstrap
from app import calc, queries as q

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")
bootstrap()

st.title("📊 Dashboard")

units = q.list_inventory_units()
sales = q.list_sales()
shipments = q.list_shipments()

# ---------------------------------------------------------------- KPIs ----
in_stock = units[units["status"] == "in_stock"] if not units.empty else units
inventory_value = float(in_stock["landed_cost"].sum()) if not in_stock.empty else 0.0

profit_table = calc.profit_table_for_sales(sales) if not sales.empty else pd.DataFrame()

total_revenue = float(profit_table["revenue"].sum()) if not profit_table.empty else 0.0
total_take_home = float(profit_table["your_take_home"].sum()) if not profit_table.empty else 0.0
total_investor_cut = float(profit_table["investor_cut_total"].sum()) if not profit_table.empty else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Inventory value (landed cost, in stock)", f"${inventory_value:,.0f}")
c2.metric("Total sales revenue", f"${total_revenue:,.0f}")
c3.metric("Your take-home profit", f"${total_take_home:,.0f}")
c4.metric("Paid out to investors", f"${total_investor_cut:,.0f}")

st.divider()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Inventory by status")
    if not units.empty:
        status_counts = units["status"].value_counts().rename_axis("status").reset_index(name="units")
        st.bar_chart(status_counts.set_index("status"))
    else:
        st.caption("No inventory yet.")

with col_right:
    st.subheader("Your take-home profit by shipment")
    if not profit_table.empty:
        by_shipment = profit_table.groupby("shipment_reference")["your_take_home"].sum().sort_values(ascending=False)
        st.bar_chart(by_shipment)
    else:
        st.caption("No sales recorded yet.")

st.divider()

col_left2, col_right2 = st.columns(2)

with col_left2:
    st.subheader("Profit share by partner (Abracom / Fagner / ...)")
    if not profit_table.empty:
        by_partner = profit_table.groupby("partner_name", dropna=True)["partner_gross"].sum().sort_values(ascending=False)
        if not by_partner.empty:
            st.bar_chart(by_partner)
        else:
            st.caption("No deals with a partner split yet.")
    else:
        st.caption("No sales recorded yet.")

with col_right2:
    st.subheader("Paid to investors")
    if not sales.empty:
        rows = []
        for _, sale in sales.iterrows():
            bd = calc.compute_sale_profit(sale)
            for cut in bd.investor_cuts:
                rows.append({"investor": cut.investor_name, "amount": cut.amount})
        if rows:
            inv_df = pd.DataFrame(rows).groupby("investor")["amount"].sum().sort_values(ascending=False)
            st.bar_chart(inv_df)
        else:
            st.caption("No investor-funded shipments have sales yet.")
    else:
        st.caption("No sales recorded yet.")

st.divider()
st.subheader("Open shipments")
if not shipments.empty:
    open_shipments = shipments[shipments["status"] != "closed"]
    st.dataframe(
        open_shipments[["reference", "order_date", "eta_date", "destination", "deal_type_name", "status"]],
        use_container_width=True, hide_index=True,
    )
else:
    st.caption("No shipments yet -- add one under Shipments.")
