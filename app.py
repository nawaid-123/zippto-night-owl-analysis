
import streamlit as st
import pandas as pd
import plotly.express as px
import zipfile

# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Are late-night orders making or losing money?")

# Business cost assumptions
GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST_PER_STORE = 2300.0

# =====================================================
# LOAD DATA
# =====================================================

@st.cache_data
def load_data():

    # Load orders from ZIP file
    with zipfile.ZipFile("Zippto_Final_Orders.zip", "r") as z:

        csv_files = [
            name for name in z.namelist()
            if name.lower().endswith(".csv")
        ]

        if not csv_files:
            raise ValueError(
                "No CSV file found inside Zippto_Final_Orders.zip"
            )

        with z.open(csv_files[0]) as file:
            orders = pd.read_csv(file)

    # Load supporting files
    rider_cost = pd.read_csv("cost_rider_by_hour.csv")
    stores = pd.read_csv("stores.csv")
    experiment = pd.read_csv("experiment_assignment.csv")

    return orders, rider_cost, stores, experiment


try:
    df, rider_cost, stores, experiment = load_data()

except Exception as e:
    st.error(f"Unable to load data: {e}")
    st.info(
        "Check that Zippto_Final_Orders.zip and all supporting "
        "CSV files are uploaded to your GitHub repository."
    )
    st.stop()


# =====================================================
# DATA VALIDATION
# =====================================================

required_order_columns = [
    "order_id",
    "customer_id",
    "store_id",
    "city",
    "status",
    "is_test",
    "created_at_ist",
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes"
]

missing_columns = [
    col for col in required_order_columns
    if col not in df.columns
]

if missing_columns:
    st.error(f"Missing order columns: {missing_columns}")
    st.stop()


# =====================================================
# DATA CLEANING
# =====================================================

df["created_at_ist"] = pd.to_datetime(
    df["created_at_ist"],
    errors="coerce"
)

numeric_columns = [
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

rows_before_cleaning = len(df)

df = df.dropna(
    subset=["created_at_ist", "order_id", "customer_id"]
).copy()

df["status"] = df["status"].astype(str).str.upper().str.strip()

df["is_test"] = (
    df["is_test"]
    .astype(str)
    .str.lower()
    .str.strip()
)

df = df[
    (df["status"] == "DELIVERED")
    & (df["is_test"].isin(["false", "0", "no"]))
].copy()

df["hour"] = df["created_at_ist"].dt.hour

df["date"] = df["created_at_ist"].dt.date

df["week"] = (
    df["created_at_ist"]
    .dt.to_period("W")
    .astype(str)
)

df["time_period"] = df["hour"].apply(
    lambda hour: "Night" if 0 <= hour < 4 else "Day"
)

# Check for duplicate order IDs
duplicate_orders = df["order_id"].duplicated().sum()

df = df.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()


# =====================================================
# RIDER COST
# =====================================================

rider_cost["hour"] = pd.to_numeric(
    rider_cost["hour"],
    errors="coerce"
)

rider_cost["rider_cost_per_order"] = pd.to_numeric(
    rider_cost["rider_cost_per_order"],
    errors="coerce"
)

rider_cost = rider_cost.dropna(
    subset=["hour", "rider_cost_per_order"]
)

rider_cost = rider_cost.drop_duplicates(
    subset=["hour"],
    keep="last"
)

df = df.merge(
    rider_cost[["hour", "rider_cost_per_order"]],
    on="hour",
    how="left",
    validate="many_to_one"
)

missing_rider_cost = df["rider_cost_per_order"].isna().sum()

if missing_rider_cost > 0:
    st.error(
        f"{missing_rider_cost:,} orders have no matching rider cost. "
        "Please check cost_rider_by_hour.csv. The dashboard will "
        "not treat missing rider costs as zero."
    )
    st.stop()


# =====================================================
# REVENUE AND CONTRIBUTION BEFORE STORE COST
# =====================================================

df["net_revenue"] = (
    GROSS_MARGIN * (df["gmv"] - df["discount"])
    + df["delivery_fee"]
)

df["packaging_cost"] = PACKAGING_COST

df["contribution_before_store_cost"] = (
    df["net_revenue"]
    - df["rider_cost_per_order"]
    - df["packaging_cost"]
)


# =====================================================
# NIGHT-ENABLED STORES
# =====================================================

stores["night_enabled"] = (
    stores["night_enabled"]
    .astype(str)
    .str.lower()
    .str.strip()
    .isin(["true", "1", "yes"])
)

night_stores = stores[
    stores["night_enabled"]
].copy()

# =====================================================
# EXPERIMENT ASSIGNMENT
# =====================================================

experiment = experiment.drop_duplicates(
    subset=["customer_id"],
    keep="first"
)

df = df.merge(
    experiment[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left",
    validate="many_to_one"
)

df["experiment_group"] = (
    df["experiment_group"].fillna("Unassigned")
)


# =====================================================
# SIDEBAR FILTERS
# =====================================================

st.sidebar.header("Dashboard Filters")

city_options = (
    ["All"] + sorted(df["city"].dropna().unique().tolist())
)

week_options = (
    ["All"] + sorted(df["week"].dropna().unique().tolist())
)

period_options = ["All", "Night", "Day"]

group_options = (
    ["All"]
    + sorted(df["experiment_group"].dropna().unique().tolist())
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


# =====================================================
# APPLY FILTERS
# =====================================================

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


# =====================================================
# TOTAL NIGHT STORE COST
# =====================================================

# Calculate applicable store cost using City and Week filters.
# Experiment Group does not change store operating costs.

cost_scope = df.copy()

if selected_city != "All":
    cost_scope = cost_scope[
        cost_scope["city"] == selected_city
    ]

if selected_week != "All":
    cost_scope = cost_scope[
        cost_scope["week"] == selected_week
    ]

number_of_nights = cost_scope["date"].nunique()

if selected_city == "All":
    enabled_store_count = len(night_stores)
else:
    enabled_store_count = len(
        night_stores[
            night_stores["city"] == selected_city
        ]
    )

total_night_store_cost = (
    enabled_store_count
    * number_of_nights
    * NIGHT_STORE_COST_PER_STORE
)

# DAX equivalent:
# IncludesNight = CONTAINS(VALUES(time_period), "Night")

includes_night = (
    filtered["time_period"].eq("Night").any()
)

applicable_night_cost = (
    total_night_store_cost if includes_night else 0
)


# =====================================================
# FINAL CONTRIBUTION MARGIN
# =====================================================

total_orders = len(filtered)

total_contribution_before_store_cost = (
    filtered["contribution_before_store_cost"].sum()
)

total_margin = (
    total_contribution_before_store_cost
    - applicable_night_cost
)

margin_per_order = (
    total_margin / total_orders
    if total_orders > 0 else 0
)

# Allocate the store cost across Night orders for
# order-level charts. The total KPI uses the DAX formula.

filtered["night_store_cost"] = 0.0

night_mask = filtered["time_period"] == "Night"

night_order_count = night_mask.sum()

if includes_night and night_order_count > 0:

    filtered.loc[
        night_mask,
        "night_store_cost"
    ] = applicable_night_cost / night_order_count

filtered["contribution_margin"] = (
    filtered["contribution_before_store_cost"]
    - filtered["night_store_cost"]
)


# =====================================================
# MAIN BUSINESS KPIs
# =====================================================

total_gmv = filtered["gmv"].sum()

aov = (
    total_gmv / total_orders
    if total_orders > 0 else 0
)

total_revenue = filtered["net_revenue"].sum()

on_time_orders = (
    filtered["delivered_minutes"]
    .le(filtered["promised_minutes"])
    .sum()
)

on_time_rate = (
    on_time_orders * 100 / total_orders
    if total_orders > 0 else 0
)

night_orders = (
    filtered["time_period"] == "Night"
).sum()

night_share = (
    night_orders * 100 / total_orders
    if total_orders > 0 else 0
)

night_customers = (
    filtered[filtered["time_period"] == "Night"]
    .groupby("customer_id")
    .size()
)

repeat_rate = (
    (night_customers >= 2).sum()
    * 100 / len(night_customers)
    if len(night_customers) > 0 else 0
)


# =====================================================
# DASHBOARD DISPLAY
# =====================================================

st.subheader("📊 Business Performance")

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
    "Contribution Margin per Order",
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


# =====================================================
# COST BREAKDOWN
# =====================================================

st.subheader("💰 Revenue and Cost Breakdown")

packaging_total = total_orders * PACKAGING_COST

rider_total = filtered["rider_cost_per_order"].sum()

cost_breakdown = pd.DataFrame({
    "Component": [
        "Net Revenue",
        "Rider Cost",
        "Packaging Cost",
        "Night Store Cost",
        "Contribution Margin"
    ],
    "Amount": [
        total_revenue,
        -rider_total,
        -packaging_total,
        -applicable_night_cost,
        total_margin
    ]
})

st.dataframe(
    cost_breakdown,
    use_container_width=True,
    hide_index=True
)

st.caption(
    f"Night-enabled stores: {enabled_store_count} | "
    f"Dates in selected period: {number_of_nights} | "
    f"Applicable night store cost: ₹{applicable_night_cost:,.0f}"
)

st.divider()


# =====================================================
# CITY PERFORMANCE
# =====================================================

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

col1, col2 = st.columns(2)

with col1:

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

with col2:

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

st.dataframe(
    city_data,
    use_container_width=True,
    hide_index=True
)

st.divider()


# =====================================================
# NIGHT VS DAY PERFORMANCE
# =====================================================

st.subheader("🌙 Night vs Day Performance")

period_data = filtered.groupby(
    "time_period",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    GMV=("gmv", "sum"),
    AOV=("gmv", "mean"),
    Net_Revenue=("net_revenue", "sum"),
    Contribution_Margin=("contribution_margin", "sum")
)

period_data["On_Time_Orders"] = (
    filtered.assign(
        on_time=(
            filtered["delivered_minutes"]
            <= filtered["promised_minutes"]
        )
    )
    .groupby("time_period")["on_time"]
    .sum()
    .reindex(period_data["time_period"])
    .values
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
    use_container_width=True,
    hide_index=True
)

st.divider()


# =====================================================
# WEEKLY TREND
# =====================================================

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

fig_week_margin = px.line(
    weekly_data,
    x="week",
    y="Contribution_Margin",
    markers=True,
    title="Weekly Contribution Margin"
)

st.plotly_chart(
    fig_week_margin,
    use_container_width=True
)

st.divider()


# =====================================================
# EXPERIMENT ANALYSIS
# =====================================================

st.subheader("🧪 Free Delivery Experiment")

experiment_data = filtered[
    filtered["experiment_group"] != "Unassigned"
].groupby(
    "experiment_group",
    as_index=False
).agg(
    Orders=("order_id", "count"),
    Customers_With_Orders=("customer_id", "nunique"),
    GMV=("gmv", "sum"),
    AOV=("gmv", "mean")
)

if not experiment_data.empty:

    experiment_data["Orders_per_Active_Customer"] = (
        experiment_data["Orders"]
        / experiment_data["Customers_With_Orders"]
    )

    st.dataframe(
        experiment_data,
        use_container_width=True,
        hide_index=True
    )

    fig_exp = px.bar(
        experiment_data,
        x="experiment_group",
        y="Orders_per_Active_Customer",
        color="experiment_group",
        title="Orders per Customer with Orders"
    )

    st.plotly_chart(
        fig_exp,
        use_container_width=True
    )

else:
    st.info(
        "No experiment assignments matched the selected filters."
    )


# =====================================================
# DATA QUALITY
# =====================================================

st.divider()

st.subheader("🔍 Data Quality Check")

q1, q2, q3 = st.columns(3)

q1.metric(
    "Rows After Cleaning",
    f"{len(df):,}"
)

q2.metric(
    "Duplicate Orders Removed",
    f"{duplicate_orders:,}"
)

q3.metric(
    "Rows Removed During Cleaning",
    f"{rows_before_cleaning - len(df):,}"
)

st.caption(
    "Data is loaded without skipping malformed CSV records. "
    "If the source CSV has parsing errors, the dashboard displays "
    "an error instead of silently dropping records."
)


# =====================================================
# ORDER DETAILS
# =====================================================

st.subheader("📋 Order Details")

with st.expander("View filtered order data"):

    st.dataframe(
        filtered,
        use_container_width=True
    )


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "Zippto Night Owl | "
    "Net Revenue = 22% × (GMV − Discount) + Delivery Fee | "
    "Contribution Margin = Contribution Before Store Cost "
    "− Applicable Night Store Cost"
)

st.caption(
    "Refund rate is not calculated because refund-level data "
    "is not currently loaded into this dashboard. "
    "Experiment results show orders per active customer, "
    "not a randomized assigned-user lift."
)
