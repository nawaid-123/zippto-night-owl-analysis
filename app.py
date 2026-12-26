
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Are late-night orders making or losing money?")

@st.cache_data
def load_data():
    return pd.read_csv(
    "Zippto_Final_Orders.csv",
    engine="python",
    on_bad_lines="warn"
)

df = load_data()

# Prepare data
df["created_at_ist"] = pd.to_datetime(
    df["created_at_ist"], errors="coerce"
)
df["gmv"] = pd.to_numeric(df["gmv"], errors="coerce").fillna(0)
df["discount"] = pd.to_numeric(df["discount"], errors="coerce").fillna(0)
df["delivery_fee"] = pd.to_numeric(df["delivery_fee"], errors="coerce").fillna(0)

# Filters
st.sidebar.header("Dashboard Filters")

cities = ["All"] + sorted(df["city"].dropna().unique().tolist())
selected_city = st.sidebar.selectbox("Select City", cities)

periods = ["All"] + sorted(df["time_period"].dropna().unique().tolist())
selected_period = st.sidebar.selectbox("Select Time Period", periods)

filtered = df.copy()

if selected_city != "All":
    filtered = filtered[filtered["city"] == selected_city]

if selected_period != "All":
    filtered = filtered[filtered["time_period"] == selected_period]

# KPIs
total_orders = len(filtered)
total_gmv = filtered["gmv"].sum()
average_order_value = total_gmv / total_orders if total_orders else 0
net_gmv = (filtered["gmv"] - filtered["discount"]).sum()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Orders", f"{total_orders:,}")
c2.metric("Total GMV", f"₹{total_gmv:,.2f}")
c3.metric("Average Order Value", f"₹{average_order_value:,.2f}")
c4.metric("GMV less Discounts", f"₹{net_gmv:,.2f}")

st.divider()

# City analysis
st.subheader("Orders by City")
city_data = (
    filtered.groupby("city", as_index=False)
    .agg(Orders=("gmv", "count"), GMV=("gmv", "sum"))
)

fig_city = px.bar(
    city_data,
    x="city",
    y="Orders",
    color="city",
    title="Order Volume by City"
)
st.plotly_chart(fig_city, use_container_width=True)

# Night vs Day
st.subheader("Night vs Day Performance")

if "time_period" in filtered.columns:
    period_data = (
        filtered.groupby("time_period", as_index=False)
        .agg(Orders=("gmv", "count"), GMV=("gmv", "sum"))
    )

    fig_period = px.bar(
        period_data,
        x="time_period",
        y="GMV",
        color="time_period",
        title="GMV by Time Period"
    )
    st.plotly_chart(fig_period, use_container_width=True)

# Raw data
with st.expander("View Order Data"):
    st.dataframe(filtered, use_container_width=True)

st.caption("Zippto Night Owl | Data Analytics Project")
