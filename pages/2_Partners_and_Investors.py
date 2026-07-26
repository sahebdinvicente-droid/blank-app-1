import streamlit as st

from app.bootstrap import bootstrap
from app import queries as q

st.set_page_config(page_title="Partners & Investors", page_icon="🤝", layout="wide")
bootstrap()

st.title("🤝 Partners & Investors")
st.caption(
    "Partners are counterparties who split revenue or profit with you on a "
    "shipment (Abracom, Brazil Ops Team, Fagner, ...). Investors put up "
    "capital and take a cut of *your* share. Deal types are the reusable "
    "split formulas you attach to a shipment."
)

tab_partners, tab_investors, tab_deals = st.tabs(["Partners", "Investors", "Deal Types"])

# --------------------------------------------------------------- Partners --
with tab_partners:
    st.subheader("Partners")
    partners = q.list_partners()
    st.dataframe(partners, use_container_width=True, hide_index=True)

    with st.form("add_partner"):
        st.markdown("**Add a partner**")
        name = st.text_input("Name")
        role = st.selectbox("Role", ["ops_partner", "holding", "reseller", "other"])
        notes = st.text_area("Notes", "")
        if st.form_submit_button("Add partner"):
            if name.strip():
                q.add_partner(name.strip(), role, notes)
                st.success(f"Added partner '{name}'.")
                st.rerun()
            else:
                st.error("Name is required.")

# -------------------------------------------------------------- Investors --
with tab_investors:
    st.subheader("Investors")
    investors = q.list_investors()
    st.dataframe(investors, use_container_width=True, hide_index=True)

    with st.form("add_investor"):
        st.markdown("**Add an investor**")
        name = st.text_input("Name", key="inv_name")
        default_cut = st.number_input("Default cut of your share (%)", min_value=0.0, max_value=100.0, value=40.0, step=1.0)
        contact = st.text_input("Contact", "")
        notes = st.text_area("Notes", "", key="inv_notes")
        if st.form_submit_button("Add investor"):
            if name.strip():
                q.add_investor(name.strip(), default_cut, contact, notes)
                st.success(f"Added investor '{name}'.")
                st.rerun()
            else:
                st.error("Name is required.")

# ------------------------------------------------------------- Deal Types --
with tab_deals:
    st.subheader("Deal types (split formulas)")
    deal_types = q.list_deal_types()
    if not deal_types.empty:
        st.dataframe(
            deal_types[[
                "name", "structure", "ops_fee_pct", "user_split_pct",
                "partner_split_pct", "partner_name", "ops_partner_name", "notes",
            ]],
            use_container_width=True, hide_index=True,
        )
    else:
        st.caption("No deal types yet.")

    st.markdown(
        "- **brazil_split**: revenue minus an off-the-top ops fee, remainder split between you and the partner.\n"
        "- **profit_share**: (sale price minus your unit cost) split between you and the partner, e.g. Fagner 50/50."
    )

    partners = q.list_partners()
    partner_options = {"(none)": None} | {row["name"]: row["id"] for _, row in partners.iterrows()}

    with st.form("add_deal_type"):
        st.markdown("**Add a deal type**")
        name = st.text_input("Deal name", placeholder="e.g. Brazil / Abracom v2")
        structure = st.selectbox("Structure", ["brazil_split", "profit_share"])
        ops_fee_pct = st.number_input("Ops fee % (off the top, brazil_split only)", min_value=0.0, max_value=100.0, value=20.0, step=1.0)
        user_split_pct = st.number_input("Your split %", min_value=0.0, max_value=100.0, value=50.0, step=1.0)
        partner_split_pct = st.number_input("Partner split %", min_value=0.0, max_value=100.0, value=50.0, step=1.0)
        partner_name = st.selectbox("Partner (splits with you)", list(partner_options.keys()))
        ops_partner_name = st.selectbox("Ops partner (takes the off-the-top fee, brazil_split only)", list(partner_options.keys()))
        notes = st.text_area("Notes", "", key="deal_notes")
        if st.form_submit_button("Add deal type"):
            if name.strip():
                q.add_deal_type(
                    name.strip(), structure, ops_fee_pct, user_split_pct, partner_split_pct,
                    partner_options[partner_name], partner_options[ops_partner_name], notes,
                )
                st.success(f"Added deal type '{name}'.")
                st.rerun()
            else:
                st.error("Name is required.")
