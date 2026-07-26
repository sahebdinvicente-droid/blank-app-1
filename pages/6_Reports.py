import streamlit as st

from app.bootstrap import bootstrap
from app import calc, queries as q

st.set_page_config(page_title="Reports", page_icon="📈", layout="wide")
bootstrap()

st.title("📈 Reports")

sales = q.list_sales()
if sales.empty:
    st.info("No sales recorded yet -- reports will populate once you record sales.")
    st.stop()

profit_table = calc.profit_table_for_sales(sales)

st.subheader("Profit per bike")
st.dataframe(profit_table, use_container_width=True, hide_index=True)
st.download_button(
    "Download profit-per-bike CSV",
    profit_table.to_csv(index=False).encode("utf-8"),
    file_name="profit_per_bike.csv",
    mime="text/csv",
)

st.divider()

c1, c2 = st.columns(2)
with c1:
    st.subheader("Profit by shipment")
    by_shipment = profit_table.groupby("shipment_reference").agg(
        units_sold=("sale_id", "count"),
        revenue=("revenue", "sum"),
        your_take_home=("your_take_home", "sum"),
    ).reset_index()
    st.dataframe(by_shipment, use_container_width=True, hide_index=True)

with c2:
    st.subheader("Profit by partner")
    by_partner = profit_table.dropna(subset=["partner_name"]).groupby("partner_name").agg(
        units_sold=("sale_id", "count"),
        partner_gross=("partner_gross", "sum"),
    ).reset_index()
    st.dataframe(by_partner, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Profit by investor")
rows = []
for _, sale in sales.iterrows():
    bd = calc.compute_sale_profit(sale)
    for cut in bd.investor_cuts:
        rows.append({
            "investor": cut.investor_name,
            "sale_id": sale["id"],
            "amount": cut.amount,
        })
if rows:
    import pandas as pd
    inv_df = pd.DataFrame(rows).groupby("investor").agg(
        payouts=("sale_id", "count"),
        total_paid=("amount", "sum"),
    ).reset_index()
    st.dataframe(inv_df, use_container_width=True, hide_index=True)
else:
    st.caption("No investor-funded shipments have sales yet.")

st.divider()
st.subheader("Profit by model")
by_model = profit_table.groupby("model").agg(
    units_sold=("sale_id", "count"),
    revenue=("revenue", "sum"),
    your_take_home=("your_take_home", "sum"),
).reset_index()
st.dataframe(by_model, use_container_width=True, hide_index=True)
