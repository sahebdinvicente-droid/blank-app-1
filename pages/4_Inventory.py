import streamlit as st

from app.bootstrap import bootstrap
from app import queries as q

st.set_page_config(page_title="Inventory", page_icon="📦", layout="wide")
bootstrap()

st.title("📦 Inventory")

units = q.list_inventory_units()
if units.empty:
    st.info("No inventory yet -- generate units from a shipment on the Shipments page.")
    st.stop()

c1, c2, c3 = st.columns(3)
shipment_filter = c1.selectbox("Shipment", ["(all)"] + sorted(units["shipment_reference"].unique().tolist()))
status_filter = c2.selectbox("Status", ["(all)"] + sorted(units["status"].unique().tolist()))
model_filter = c3.selectbox("Model", ["(all)"] + sorted(units["model"].unique().tolist()))

filtered = units.copy()
if shipment_filter != "(all)":
    filtered = filtered[filtered["shipment_reference"] == shipment_filter]
if status_filter != "(all)":
    filtered = filtered[filtered["status"] == status_filter]
if model_filter != "(all)":
    filtered = filtered[filtered["model"] == model_filter]

m1, m2, m3 = st.columns(3)
m1.metric("Units shown", len(filtered))
m2.metric("In stock", int((filtered["status"] == "in_stock").sum()))
m3.metric("Landed cost value", f"${filtered.loc[filtered['status'] == 'in_stock', 'landed_cost'].sum():,.2f}")

st.dataframe(
    filtered[["unit_code", "model", "color", "shipment_reference", "landed_cost", "status", "location"]],
    use_container_width=True, hide_index=True,
)

st.divider()
st.subheader("Update a unit's status")
st.caption("To record a sale, use the Sales page -- it sets status to 'sold' automatically.")
non_sold = filtered[filtered["status"] != "sold"]
unit_options = {row["unit_code"]: row["id"] for _, row in non_sold.iterrows()}
if unit_options:
    c1, c2 = st.columns(2)
    unit_code = c1.selectbox("Unit", list(unit_options.keys()))
    new_status = c2.selectbox("New status", ["in_stock", "reserved", "lost"])
    if st.button("Update status"):
        q.update_unit_status(unit_options[unit_code], new_status)
        st.success(f"Updated {unit_code} to {new_status}.")
        st.rerun()
