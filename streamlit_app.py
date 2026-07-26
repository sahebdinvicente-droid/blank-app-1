import streamlit as st

from app.bootstrap import bootstrap
from app import queries as q

st.set_page_config(page_title="E-Bike Trading", page_icon="🛵", layout="wide")
bootstrap()

st.title("🛵 E-Bike Trading Manager")
st.write(
    "Track investment capital, container shipments, inventory, sales, and "
    "your profit split across every deal -- Brazil/Abracom, Fagner, and "
    "whoever comes next."
)

units = q.list_inventory_units()
sales = q.list_sales()
contributions = q.df("SELECT * FROM capital_contributions")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Units in stock", int((units["status"] == "in_stock").sum()) if not units.empty else 0)
col2.metric("Units sold", int((units["status"] == "sold").sum()) if not units.empty else 0)
col3.metric("Total sales recorded", len(sales))
col4.metric("Capital contributions on file", f"${contributions['amount'].sum():,.0f}" if not contributions.empty else "$0")

st.divider()
st.subheader("How this app is organized")
st.markdown(
    """
- **Dashboard** -- top-line KPIs: profit, inventory value, split by partner and investor.
- **Partners & Investors** -- manage counterparties (Abracom, Brazil Ops Team, Fagner, Mr. Zheng, Six Creation, ...) and the deal-type split formulas used to calculate profit.
- **Shipments** -- record each container: products/SKUs, freight & cost line items, deal type, and who funded it.
- **Inventory** -- every individual e-bike, its landed cost, and its status.
- **Sales** -- record a sale and see the full profit breakdown (ops fee, partner share, investor cut, your take-home) instantly.
- **Reports** -- profit per bike, by shipment, by partner, by investor -- exportable to CSV.
    """
)

st.info(
    "The example shipment **VELO-260713** was pre-loaded from the invoice and "
    "import-cost workbook you shared, so you can see the app working end to "
    "end. Open **Shipments** to confirm its deal type and add any investor "
    "funding, then edit the deal-type split percentages under **Partners & "
    "Investors** if your actual splits differ from the defaults (20% ops fee, "
    "50/50 thereafter)."
)
