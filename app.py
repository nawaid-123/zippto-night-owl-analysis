import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Zippto Night Owl",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl")
st.subheader("10-Minute Grocery Delivery Analytics")

@st.cache_data
def load_orders():
    return pd.read_csv("Zippto_Final_Orders.csv")

try:
    df = load_orders()

    st.success("Data loaded successfully!")

    col1, col2 = st.columns(2)

    col1.metric("Total Records", f"{len(df):,}")
    col2.metric("Total Columns", len(df.columns))

    st.header("Orders Data Preview")
    st.dataframe(df.head(10), use_container_width=True)

except Exception as e:
    st.error(f"Error loading data: {e}")
