import streamlit as st

st.set_page_config(page_title="Online Retail Analytics", page_icon="🛍️", layout="wide")

pages = [
    st.Page("views/overview.py", title="Business Overview", icon="📊", default=True),
    st.Page("views/customer_rfm.py", title="Customer RFM", icon="👤"),
]
st.navigation(pages).run()
