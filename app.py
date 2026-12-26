
import streamlit as st
import pandas as pd
import plotly.express as px

# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Are late-night orders making or losing money?")

# ==================================================
# LOAD DATA
# ==================================================

@st.cache_data
def load_data():

    orders = pd.read_csv(
        "Zippto_Final_Orders.csv",
        engine="python",
        on_bad_lines="warn"
    )

    rider_cost = pd.read_csv("cost_rider_by_hour.csv")
    stores = pd.read_csv("stores.csv")
    experiment = pd.read_csv("experiment_assignment.csv")

    return orders, rider_cost, stores, experiment


try:
    df, rider_cost, stores, experiment = load_data()

except Exception as e:
    st.error(f"Unable to load a required file: {e}")
    st.stop()


# ==================================================
# DATA CHECK
# ==================================================

st.subheader("Data Check")

st.write("CSV rows loaded:", len(df))

st.write(
    "CSV GMV:",
    round(pd.to_numeric(df["gmv"], errors="coerce").sum(), 2)
)

# ==================================================
# CLEAN AND PREPARE DATA
# ==================================================

df["created_at_ist"] = pd.to_datetime(
    df["created_at_ist"],
    errors="coerce"
)

for col in [
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes"
]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(
    subset=["created_at_ist", "order_id"]
).copy()

st.write("Rows before delivered/test filter:", len(df))

st.write("Status counts:")
st.write(df["status"].value_counts(dropna=False))

st.write("Test flag counts:")
st.write(df["is_test"].value_counts(dropna=False))

# Keep delivered, non-test orders

df = df[
    (df["status"].astype(str).str.upper() == "DELIVERED")
    &
    (df["is_test"].astype(str).str.lower().isin(
        ["false", "0", "no"]
    ))
].copy()

st.write("Rows after delivered/test filter:", len(df))

# Date and time columns

df["hour"] = df["created_at_ist"].dt.hour

df["time_period"] = df["hour"].apply(
    lambda h: "Night" if 0 <= h < 4 else "Day"
)

df["week"] = (
    df["created_at_ist"]
    .dt.to_period("W")
    .astype(str)
)

df["date"] = df["created_at_ist"].dt.date


# ==================================================
# NET REVENUE
# ==================================================

df["net_revenue"] = (
    0.22 * (
        df["gmv"].fillna(0)
        - df["discount"].fillna(0)
    )
    + df["delivery_fee"].fillna(0)
)


# ==================================================
# RIDER COST
# ==================================================

rider_cost["hour"] = pd.to_numeric(
    rider_cost["hour"],
    errors="coerce"
)

rider_cost["rider_cost_per_order"] = pd.to_numeric(
    rider_cost["rider_cost_per_order"],
    errors="coerce"
)

df = df.merge(
    rider_cost[["hour", "rider_cost_per_order"]],
    on="hour",
    how="left"
)

df["rider_cost_per_order"] = (
    df["rider_cost_per_order"].fillna(0)
)

df["packaging_cost"] = 7.0


# ==================================================
# STORE SETUP
# ==================================================

stores["night_enabled"] = (
    stores["night_enabled"]
    .astype(str)
    .str.lower()
    .isin(["true", "1", "yes"])
)

night_stores = stores[
    stores["night_enabled"]
].copy()


# ==================================================
# EXPERIMENT ASSIGNMENT
# ==================================================

df = df.merge(
    experiment[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left"
)

df["experiment_group"] = (
    df["experiment_group"].fillna("Unassigned")
)


# ==================================================
# DASHBOARD FILTERS
# ==================================================

st.sidebar.header("Dashboard Filters")

city_options = (
    ["All"]
    + sorted(df["city"].dropna().unique().tolist())
)

week_options = (
    ["All"]
    + sorted(df["week"].dropna().unique().tolist())
)

period_options = ["All", "Night", "Day"]

group_options = (
    ["All"]
    + sorted(
        df["experiment_group"].dropna().unique().tolist()
    )
)

selected_city = st.sidebar.selectbox(
    "City",
    city_options
)

selected_week = st.sidebar.selectbox(
    "Week",
    week_options
)

selected_period = st.sidebar.selectbox(
    "Time Period",
    period_options
)

selected_group = st.sidebar.selectbox(
    "Experiment Group",
    group_options
)

filtered = df.copy()

if selected_city != "All":
    filtered = filtered[
        filtered["city"] == selected_city
    ]

if selected_week != "All":
    filtered = filtered[
        filtered["week"] == selected_week
    ]

if selected_period != "All":
    filtered = filtered[
        filtered["time_period"] == selected_period
    ]

if selected_group != "All":
    filtered = filtered[
        filtered["experiment_group"] == selected_group
    ]

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()


# ==================================================
# CONTRIBUTION MARGIN
# ORIGINAL CALCULATION RETAINED
# ==================================================

number_of_nights = (
    filtered["created_at_ist"].dt.date.nunique()
)

if selected_period == "Day":

    total_store_cost = 0

else:

    if selected_city == "All":

        enabled_store_count = len(night_stores)

    else:

        enabled_store_count = len(
            night_stores[
                night_stores["city"] == selected_city
            ]
        )

    total_store_cost = (
        enabled_store_count
        * number_of_nights
        * 2300
    )

night_order_count = (
    filtered["time_period"] == "Night"
).sum()

if night_order_count > 0:

    store_cost_per_night_order = (
        total_store_cost / night_order_count
    )

else:

    store_cost_per_night_order = 0

filtered["night_store_cost"] = (
    filtered["time_period"].apply(
        lambda x:
        store_cost_per_night_order
        if x == "Night"
        else 0
    )
)

filtered["contribution_margin"] = (
    filtered["net_revenue"]
    - filtered["rider_cost_per_order"]
    - filtered["packaging_cost"]
    - filtered["night_store_cost"]
)


# ==================================================
# MAIN KPIs
# ==================================================

total_orders = len(filtered)

total_gmv = filtered["gmv"].sum()

aov = (
    total_gmv / total_orders
    if total_orders else 0
)

total_revenue = filtered["net_revenue"].sum()

total_margin = filtered["contribution_margin"].sum()

margin_per_order = (
    total_margin / total_orders
    if total_orders else 0
)

on_time_orders = (
    filtered["delivered_minutes"]
    <= filtered["promised_minutes"]
).sum()

on_time_rate = (
    on_time_orders * 100 / total_orders
    if total_orders else 0
)

night_customers = (
    filtered[
        filtered["time_period"] == "Night"
    ]
    .groupby("customer_id")
    .size()
)

repeat_rate = (
    (night_customers >= 2).sum()
    * 100 / len(night_customers)
    if len(night_customers) else 0
)

night_share = (
    (filtered["time_period"] == "Night").sum()
    * 100 / total_orders
    if total_orders else 0
)


# ==================================================
# BUSINESS PERFORMANCE
# ==================================================

st.subheader("Business Performance")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Delivered Orders",
    f"{total_orders:,}"
)

c2.metric(
    "Total GMV",
    f"₹{total_gmv:,.0f}"
)

c3.metric(
    "Average Order Value",
    f"₹{aov:,.2f}"
)

c4.metric(
    "Net Revenue",
    f"₹{total_revenue:,.0f}"
)

c5, c6, c7, c8 = st.columns(4)

c5.metric(
    "Contribution Margin",
    f"₹{total_margin:,.0f}"
)

c6.metric(
    "Margin per Order",
    f"₹{margin_per_order:,.2f}"
)

c7.metric(
    "On-Time Delivery",
    f"{on_time_rate:.2f}%"
)

c8.metric(
    "Night Order Share",
    f"{night_share:.2f}%"
)

st.metric(
    "Night Repeat Customer Rate",
    f"{repeat_rate:.2f}%"
)

st.divider()


# ==================================================
# CITY PERFORMANCE
# ==================================================

st.subheader("🏙️ City Performance")

city_data = filtered.groupby(
    "city",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    GMV=("gmv", "sum"),
    Net_Revenue=("net_revenue", "sum"),
    Contribution_Margin=("contribution_margin", "sum")
)

fig_city = px.bar(
    city_data,
    x="city",
    y="Orders",
    color="city",
    title="Delivered Orders by City"
)

st.plotly_chart(
    fig_city,
    use_container_width=True
)

fig_margin = px.bar(
    city_data,
    x="city",
    y="Contribution_Margin",
    color="city",
    title="Contribution Margin by City"
)

st.plotly_chart(
    fig_margin,
    use_container_width=True
)


# ==================================================
# NIGHT VS DAY
# ==================================================

st.subheader("🌙 Night vs Day Performance")

period_data = filtered.groupby(
    "time_period",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    GMV=("gmv", "sum"),
    AOV=("gmv", "mean"),
    Contribution_Margin=("contribution_margin", "sum"),
    On_Time_Orders=(
        "delivered_minutes",
        lambda x: (
            x <= filtered.loc[
                x.index,
                "promised_minutes"
            ]
        ).sum()
    )
)

period_data["On_Time_Percentage"] = (
    period_data["On_Time_Orders"]
    * 100 / period_data["Orders"]
)

col1, col2 = st.columns(2)

with col1:

    fig_period = px.bar(
        period_data,
        x="time_period",
        y="Orders",
        color="time_period",
        title="Night vs Day Orders"
    )

    st.plotly_chart(
        fig_period,
        use_container_width=True
    )

with col2:

    fig_aov = px.bar(
        period_data,
        x="time_period",
        y="AOV",
        color="time_period",
        title="Average Order Value: Night vs Day"
    )

    st.plotly_chart(
        fig_aov,
        use_container_width=True
    )

st.dataframe(
    period_data,
    use_container_width=True
)


# ==================================================
# WEEKLY TREND
# ==================================================

st.subheader("📅 Weekly Order Trend")

weekly_data = filtered.groupby(
    "week",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    GMV=("gmv", "sum"),
    Contribution_Margin=("contribution_margin", "sum")
)

fig_week = px.line(
    weekly_data,
    x="week",
    y="Orders",
    markers=True,
    title="Weekly Delivered Orders"
)

st.plotly_chart(
    fig_week,
    use_container_width=True
)


# ==================================================
# EXPERIMENT ANALYSIS
# ==================================================

st.subheader("🧪 Free Delivery Experiment")

experiment_data = filtered[
    filtered["experiment_group"] != "Unassigned"
].groupby(
    "experiment_group",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    Customers=("customer_id", "nunique"),
    AOV=("gmv", "mean"),
    GMV=("gmv", "sum"),
    Contribution_Margin=("contribution_margin", "sum")
)

if not experiment_data.empty:

    experiment_data["Orders_per_Customer"] = (
        experiment_data["Orders"]
        / experiment_data["Customers"]
    )

    st.dataframe(
        experiment_data,
        use_container_width=True
    )

    fig_exp = px.bar(
        experiment_data,
        x="experiment_group",
        y="Orders_per_Customer",
        color="experiment_group",
        title="Orders per Customer"
    )

    st.plotly_chart(
        fig_exp,
        use_container_width=True
    )

else:

    st.info(
        "No experiment assignments matched the selected filters."
    )


# ==================================================
# ORDER DETAILS
# ==================================================

st.subheader("📋 Order Details")

with st.expander("View filtered order data"):

    st.dataframe(
        filtered,
        use_container_width=True
    )


# ==================================================
# FOOTER
# ==================================================

st.caption(
    "Zippto Night Owl | Contribution margin uses the supplied "
    "cost assumptions. Refund rate and experiment conversion "
    "require additional source data."
)
