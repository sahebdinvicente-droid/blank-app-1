import streamlit as st

from app.bootstrap import bootstrap
from app import calc, queries as q

st.set_page_config(page_title="Shipments", page_icon="🚢", layout="wide")
bootstrap()

st.title("🚢 Shipments / Containers")

shipments = q.list_shipments()

with st.expander("➕ Add a new shipment", expanded=shipments.empty):
    deal_types = q.list_deal_types()
    deal_options = {"(unassigned)": None} | {row["name"]: row["id"] for _, row in deal_types.iterrows()}

    with st.form("add_shipment"):
        c1, c2 = st.columns(2)
        reference = c1.text_input("Reference / invoice #", placeholder="e.g. VELO-260901")
        deal_type_name = c2.selectbox("Deal type", list(deal_options.keys()))
        order_date = c1.date_input("Order date")
        eta_date = c2.date_input("ETA date")
        origin = c1.text_input("Origin", "Hangzhou, China")
        destination = c2.text_input("Destination", "Belem, Brazil")
        fx_rate = c1.number_input("FX rate (e.g. USD->BRL, optional)", min_value=0.0, value=0.0, step=0.01)
        freight_cost = c2.number_input("Freight cost (USD, you front this)", min_value=0.0, value=0.0, step=50.0)
        insurance_cost = c1.number_input("Insurance cost (USD)", min_value=0.0, value=0.0, step=10.0)
        status = c2.selectbox("Status", ["ordered", "in_transit", "received", "closed"])
        notes = st.text_area("Notes", "")
        if st.form_submit_button("Create shipment"):
            if reference.strip():
                q.add_shipment(
                    reference.strip(), str(order_date), str(eta_date), origin, destination,
                    deal_options[deal_type_name], fx_rate or None, freight_cost, insurance_cost,
                    status, notes,
                )
                st.success(f"Created shipment {reference}.")
                st.rerun()
            else:
                st.error("Reference is required.")

if shipments.empty:
    st.info("No shipments yet -- add one above.")
    st.stop()

st.divider()
ref_options = {row["reference"]: row["id"] for _, row in shipments.iterrows()}
selected_ref = st.selectbox("Select a shipment to manage", list(ref_options.keys()))
shipment_id = ref_options[selected_ref]
shipment = q.get_shipment(shipment_id)

st.subheader(f"Shipment: {shipment['reference']}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Status", shipment["status"])
c2.metric("Freight cost", f"${shipment['freight_cost']:,.2f}")
c3.metric("Insurance cost", f"${shipment['insurance_cost']:,.2f}")
c4.metric("FX rate", shipment["fx_rate"] or "-")
if shipment["notes"]:
    st.caption(shipment["notes"])

new_status = st.selectbox(
    "Update status", ["ordered", "in_transit", "received", "closed"],
    index=["ordered", "in_transit", "received", "closed"].index(shipment["status"]),
    key="status_update",
)
if new_status != shipment["status"]:
    if st.button("Save status"):
        q.update_shipment_status(shipment_id, new_status)
        st.rerun()

tab_products, tab_costs, tab_capital, tab_inventory = st.tabs(
    ["Products / SKUs", "Cost line items", "Capital contributions", "Generate inventory"]
)

# ------------------------------------------------------------- products ----
with tab_products:
    products = q.list_shipment_products(shipment_id)
    st.dataframe(products, use_container_width=True, hide_index=True)
    if not products.empty:
        total_fob = float((products["quantity"] * products["fob_unit_price"]).sum())
        st.caption(f"Total FOB value: ${total_fob:,.2f} across {int(products['quantity'].sum())} units")

    with st.form("add_product"):
        st.markdown("**Add a product/SKU line**")
        c1, c2, c3 = st.columns(3)
        model = c1.text_input("Model", placeholder="e.g. TANK")
        color_config = c2.text_input("Color configuration", placeholder="e.g. 30 Black / 11 Gray / 11 Blue")
        quantity = c3.number_input("Quantity", min_value=1, value=1, step=1)
        fob_unit_price = c1.number_input("FOB unit price (USD)", min_value=0.0, value=0.0, step=5.0)
        if st.form_submit_button("Add product line"):
            if model.strip():
                q.add_shipment_product(shipment_id, model.strip(), color_config, int(quantity), fob_unit_price)
                st.success(f"Added {quantity}x {model}.")
                st.rerun()
            else:
                st.error("Model is required.")

# --------------------------------------------------------------- costs -----
with tab_costs:
    st.caption(
        "Informational ledger of import taxes, operational fees, and tax "
        "credits for this shipment (e.g. who pays what under the Brazil "
        "deal). These do not change your own landed cost, which is FOB + "
        "freight/insurance you fronted -- see the Profit calc on the Sales page."
    )
    costs = q.list_shipment_costs(shipment_id)
    st.dataframe(costs, use_container_width=True, hide_index=True)
    if not costs.empty:
        st.caption(f"Net total: ${costs['amount'].sum():,.2f}")

    with st.form("add_cost"):
        st.markdown("**Add a cost line item**")
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", ["import_tax", "operational", "credit", "other"])
        description = c2.text_input("Description")
        amount = c3.number_input("Amount (USD, negative for credits)", value=0.0, step=10.0)
        paid_by = st.text_input("Paid by", placeholder="e.g. Abracom Holding")
        if st.form_submit_button("Add cost line"):
            if description.strip():
                q.add_shipment_cost(shipment_id, category, description.strip(), amount, paid_by)
                st.success("Added cost line.")
                st.rerun()
            else:
                st.error("Description is required.")

# ----------------------------------------------------------- capital ------
with tab_capital:
    st.caption(
        "Record which investor(s) funded this shipment and how much. Their "
        "cut is applied to *your* net profit share, prorated by their share "
        "of the total capital on this shipment."
    )
    contributions = q.list_capital_contributions(shipment_id)
    st.dataframe(
        contributions[["investor_name", "amount", "contributed_date", "cut_pct", "default_cut_pct", "notes"]] if not contributions.empty else contributions,
        use_container_width=True, hide_index=True,
    )

    investors = q.list_investors()
    if investors.empty:
        st.info("Add an investor first under Partners & Investors.")
    else:
        investor_options = {row["name"]: row["id"] for _, row in investors.iterrows()}
        with st.form("add_contribution"):
            st.markdown("**Add a capital contribution**")
            c1, c2, c3 = st.columns(3)
            investor_name = c1.selectbox("Investor", list(investor_options.keys()))
            amount = c2.number_input("Amount (USD)", min_value=0.0, value=0.0, step=100.0)
            contributed_date = c3.date_input("Date contributed")
            cut_override = st.number_input(
                "Cut % override (blank/0 = use investor default)", min_value=0.0, max_value=100.0, value=0.0, step=1.0
            )
            notes = st.text_input("Notes", "", key="contrib_notes")
            if st.form_submit_button("Add contribution"):
                q.add_capital_contribution(
                    shipment_id, investor_options[investor_name], amount, str(contributed_date),
                    cut_override or None, notes,
                )
                st.success(f"Recorded ${amount:,.2f} from {investor_name}.")
                st.rerun()

# --------------------------------------------------------- inventory gen --
with tab_inventory:
    st.caption(
        "Once products are entered, generate the individual inventory "
        "units (one row per bike) with landed cost = FOB unit price + "
        "freight/insurance allocated pro-rata by FOB value. Safe to click "
        "again after adding more products -- it only creates missing units."
    )
    if st.button("Generate / refresh inventory units"):
        calc.allocate_landed_costs(shipment_id)
        st.success("Inventory units generated.")
        st.rerun()

    units = q.list_inventory_units(shipment_id=shipment_id)
    st.dataframe(units, use_container_width=True, hide_index=True)
