
import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Night Delivery Performance | Business Analytics Project")

BASE_DIR = Path(__file__).parent

ORDERS_FILE = BASE_DIR / "Zippto_Final_Orders.csv"
RIDER_FILE = BASE_DIR / "cost_rider_by_hour.csv"
STORES_FILE = BASE_DIR / "stores.csv"
ASSIGNMENT_FILE = BASE_DIR / "experiment_assignment.csv"
COST_FILE = BASE_DIR / "cost_sheet.json"

# ==================================================
# 2. LOAD DATA
# ==================================================

@st.cache_data
def load_data():

    # Skip malformed CSV records temporarily
    orders = pd.read_csv(
        ORDERS_FILE,
        engine="python",
        on_bad_lines="skip"
    )

    riders = pd.read_csv(RIDER_FILE)
    stores = pd.read_csv(STORES_FILE)
    assignment = pd.read_csv(ASSIGNMENT_FILE)

    with open(COST_FILE, "r") as file:
        costs = json.load(file)

    # Clean column names
    for df in [orders, riders, stores, assignment]:
        df.columns = df.columns.str.strip()

    # Check required columns
    required_orders = [
        "order_id", "customer_id", "store_id", "city",
        "status", "gmv", "discount", "delivery_fee",
        "promised_minutes", "delivered_minutes",
        "is_test", "created_at_ist"
    ]

    missing = [
        col for col in required_orders
        if col not in orders.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns in orders CSV: {missing}"
        )

    # Convert dates
    orders["created_at_ist"] = pd.to_datetime(
        orders["created_at_ist"],
        errors="coerce"
    )

    assignment["assigned_at"] = pd.to_datetime(
        assignment["assigned_at"],
        errors="coerce"
    )

    # Convert numeric columns
    numeric_columns = [
        "gmv", "discount", "delivery_fee",
        "promised_minutes", "delivered_minutes"
    ]

    for col in numeric_columns:
        orders[col] = pd.to_numeric(
            orders[col],
            errors="coerce"
        )

    riders["hour"] = pd.to_numeric(
        riders["hour"],
        errors="coerce"
    )

    riders["rider_cost_per_order"] = pd.to_numeric(
        riders["rider_cost_per_order"],
        errors="coerce"
    )

    # Remove unusable records
    orders = orders.dropna(
        subset=[
            "order_id", "created_at_ist",
            "gmv", "promised_minutes",
            "delivered_minutes"
        ]
    ).copy()

    # Remove duplicate orders
    orders = orders.drop_duplicates(
        subset=["order_id"],
        keep="first"
    ).copy()

    # Keep delivered, non-test orders
    orders = orders[
        orders["status"].astype(str).str.upper().eq("DELIVERED")
        & orders["is_test"].astype(str).str.lower().isin(
            ["false", "0", "no"]
        )
    ].copy()

    # Derive date and hour
    orders["hour"] = orders["created_at_ist"].dt.hour
    orders["order_date"] = orders["created_at_ist"].dt.date

    # Night = 00:00 to before 04:00
    orders["time_period"] = orders["hour"].apply(
        lambda x: "Night" if 0 <= x < 4 else "Day"
    )

    # Join rider cost
    orders = orders.merge(
        riders[["hour", "rider_cost_per_order"]],
        on="hour",
        how="left"
    )

    missing_rider = orders["rider_cost_per_order"].isna().sum()

    if missing_rider > 0:
        raise ValueError(
            f"{missing_rider} orders have missing rider costs. "
            "Please check cost_rider_by_hour.csv."
        )

    # Read business cost assumptions
    gross_margin = float(costs["gross_margin_on_goods"])
    packaging_cost = float(costs["packaging_cost_per_order"])
    night_store_cost = float(
        costs["night_store_cost_per_store_per_night_inr"]
    )

    # Net revenue
    orders["net_revenue"] = (
        gross_margin * (orders["gmv"] - orders["discount"])
        + orders["delivery_fee"]
    )

    # Contribution before night-store cost
    orders["packaging_cost"] = packaging_cost

    orders["contribution_before_store_cost"] = (
        orders["net_revenue"]
        - orders["rider_cost_per_order"]
        - orders["packaging_cost"]
    )

    # On-time status - create BEFORE splitting Night and Day
    orders["is_on_time"] = (
        orders["delivered_minutes"]
        <= orders["promised_minutes"]
    )

    # Clean store data
    stores["night_enabled_clean"] = (
        stores["night_enabled"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["1", "true", "yes"])
    )

    return (
        orders,
        stores,
        assignment,
        packaging_cost,
        night_store_cost
    )


# ==================================================
# 3. LOAD DATA WITH ERROR HANDLING
# ==================================================

try:
    (
        orders,
        stores,
        assignment,
        PACKAGING_COST,
        NIGHT_STORE_COST
    ) = load_data()

except Exception as error:
    st.error(f"Data loading error: {error}")
    st.stop()


# ==================================================
# 4. DATA QUALITY WARNING
# ==================================================

st.warning(
    "PROVISIONAL RESULTS: The CSV loader skips malformed rows. "
    "The current dataset may be incomplete. Do not use these "
    "figures as final submission results."
)

st.metric(
    "Loaded Delivered Orders",
    f"{len(orders):,}"
)

st.caption(
    "Expected MySQL baseline: 173,726 orders. "
    "Loaded order count must be reconciled before final submission."
)

# ==================================================
# 5. SIDEBAR FILTERS
# ==================================================

st.sidebar.header("Dashboard Filters")

cities = sorted(orders["city"].dropna().unique())

selected_cities = st.sidebar.multiselect(
    "Select City",
    cities,
    default=cities
)

min_date = orders["order_date"].min()
max_date = orders["order_date"].max()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if len(date_range) != 2:
    st.info("Please select both start and end dates.")
    st.stop()

start_date, end_date = date_range

filtered = orders[
    orders["city"].isin(selected_cities)
    & (orders["order_date"] >= start_date)
    & (orders["order_date"] <= end_date)
].copy()

if filtered.empty:
    st.warning("No data available for the selected filters.")
    st.stop()

# ==================================================
# 6. NIGHT STORE COST
# ==================================================

selected_stores = stores[
    stores["night_enabled_clean"]
    & stores["city"].isin(selected_cities)
]

night_enabled_store_count = (
    selected_stores["store_id"].nunique()
)

calendar_nights = (
    pd.Timestamp(end_date) - pd.Timestamp(start_date)
).days + 1

total_night_store_cost = (
    night_enabled_store_count
    * calendar_nights
    * NIGHT_STORE_COST
)

# ==================================================
# 7. NIGHT AND DAY DATA
# ==================================================

night_orders = filtered[
    filtered["time_period"] == "Night"
].copy()

day_orders = filtered[
    filtered["time_period"] == "Day"
].copy()

total_orders = len(filtered)
night_order_count = len(night_orders)
day_order_count = len(day_orders)

# ==================================================
# 8. BUSINESS KPI CALCULATIONS
# ==================================================

total_gmv = filtered["gmv"].sum()
total_discount = filtered["discount"].sum()

net_gmv = total_gmv - total_discount

average_order_value = (
    total_gmv / total_orders
    if total_orders else 0
)

total_net_revenue = filtered["net_revenue"].sum()

total_rider_cost = filtered["rider_cost_per_order"].sum()

total_packaging_cost = (
    total_orders * PACKAGING_COST
)

total_contribution_before_store_cost = (
    filtered["contribution_before_store_cost"].sum()
)

night_order_share = (
    night_order_count / total_orders * 100
    if total_orders else 0
)

# ==================================================
# 9. CONTRIBUTION MARGIN - DAX EQUIVALENT
# ==================================================

# Equivalent to:
#
# IncludesNight =
# CONTAINS(
#     VALUES(final_orders[time_period]),
#     final_orders[time_period],
#     "Night"
# )
#
# ApplicableNightCost =
# IF(IncludesNight, [Total Night Store Cost], 0)
#
# Final Contribution Margin per Order =
# DIVIDE(
#     SUM([Contribution Before Store Cost])
#     - ApplicableNightCost,
#     [Total Orders],
#     0
# )

includes_night = (
    filtered["time_period"].eq("Night").any()
)

applicable_night_cost = (
    total_night_store_cost
    if includes_night
    else 0
)

final_contribution_margin = (
    total_contribution_before_store_cost
    - applicable_night_cost
)

contribution_margin_per_order = (
    final_contribution_margin / total_orders
    if total_orders else 0
)

# ==================================================
# 10. ON-TIME DELIVERY
# ==================================================

on_time_percentage = (
    filtered["is_on_time"].mean() * 100
    if total_orders else 0
)

night_on_time = (
    night_orders["is_on_time"].mean() * 100
    if night_order_count else 0
)

day_on_time = (
    day_orders["is_on_time"].mean() * 100
    if day_order_count else 0
)

# ==================================================
# 11. REPEAT CUSTOMER RATE
# ==================================================

customer_orders = filtered.groupby(
    "customer_id"
)["order_id"].nunique()

total_customers = len(customer_orders)

repeat_customers = (
    customer_orders > 1
).sum()

repeat_customer_rate = (
    repeat_customers / total_customers * 100
    if total_customers else 0
)

night_customer_orders = night_orders.groupby(
    "customer_id"
)["order_id"].nunique()

night_customers = len(night_customer_orders)

night_repeat_customers = (
    night_customer_orders > 1
).sum()

night_repeat_rate = (
    night_repeat_customers / night_customers * 100
    if night_customers else 0
)

# ==================================================
# 12. MAIN DASHBOARD
# ==================================================

st.divider()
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
    f"₹{average_order_value:,.2f}"
)

c4.metric(
    "Net Revenue",
    f"₹{total_net_revenue:,.0f}"
)

c5, c6, c7, c8 = st.columns(4)

c5.metric(
    "Contribution Margin",
    f"₹{final_contribution_margin:,.0f}"
)

c6.metric(
    "Margin per Order",
    f"₹{contribution_margin_per_order:,.2f}"
)

c7.metric(
    "On-Time Delivery",
    f"{on_time_percentage:.2f}%"
)

c8.metric(
    "Night Order Share",
    f"{night_order_share:.2f}%"
)

c9, c10, c11 = st.columns(3)

c9.metric("Night Orders", f"{night_order_count:,}")
c10.metric("Night Repeat Rate", f"{night_repeat_rate:.2f}%")
c11.metric("Repeat Customer Rate", f"{repeat_customer_rate:.2f}%")

# ==================================================
# 13. UNIT ECONOMICS
# ==================================================

st.divider()
st.subheader("Unit Economics")

unit_economics = pd.DataFrame({
    "Metric": [
        "Net Revenue",
        "Rider Cost",
        "Packaging Cost",
        "Contribution Before Store Cost",
        "Night Store Cost",
        "Final Contribution Margin"
    ],
    "Amount (₹)": [
        total_net_revenue,
        total_rider_cost,
        total_packaging_cost,
        total_contribution_before_store_cost,
        applicable_night_cost,
        final_contribution_margin
    ]
})

st.dataframe(
    unit_economics.style.format({
        "Amount (₹)": "₹{:,.2f}"
    }),
    use_container_width=True,
    hide_index=True
)

st.caption(
    f"Night store cost assumption: "
    f"{night_enabled_store_count} stores × "
    f"{calendar_nights} calendar nights × "
    f"₹{NIGHT_STORE_COST:,.0f}."
)

# ==================================================
# 14. NIGHT VS DAY COMPARISON
# ==================================================

st.divider()
st.subheader("Night vs Day Performance")

def calculate_period_metrics(data):

    count = len(data)

    if count == 0:
        return {
            "Orders": 0,
            "AOV": 0,
            "On-Time Delivery (%)": 0,
            "Contribution Before Store Cost per Order": 0
        }

    return {
        "Orders": count,
        "AOV": data["gmv"].mean(),
        "On-Time Delivery (%)": (
            data["is_on_time"].mean() * 100
        ),
        "Contribution Before Store Cost per Order": (
            data["contribution_before_store_cost"].mean()
        )
    }


comparison = pd.DataFrame({
    "Night": calculate_period_metrics(night_orders),
    "Day": calculate_period_metrics(day_orders)
}).T

st.dataframe(
    comparison.style.format({
        "Orders": "{:,.0f}",
        "AOV": "₹{:,.2f}",
        "On-Time Delivery (%)": "{:.2f}%",
        "Contribution Before Store Cost per Order": "₹{:,.2f}"
    }),
    use_container_width=True
)

# ==================================================
# 15. CITY PERFORMANCE
# ==================================================

st.divider()
st.subheader("City Performance")

city_summary = filtered.groupby("city").agg(
    Orders=("order_id", "nunique"),
    GMV=("gmv", "sum"),
    Net_GMV=("gmv", "sum"),
    Net_Revenue=("net_revenue", "sum"),
    Night_Orders=(
        "time_period",
        lambda x: (x == "Night").sum()
    )
).reset_index()

city_summary["Net_GMV"] = (
    city_summary["Net_GMV"]
    - filtered.groupby("city")["discount"].sum().values
)

city_summary["Night Order Share (%)"] = (
    city_summary["Night_Orders"]
    / city_summary["Orders"] * 100
)

st.dataframe(
    city_summary.style.format({
        "GMV": "₹{:,.2f}",
        "Net_GMV": "₹{:,.2f}",
        "Net_Revenue": "₹{:,.2f}",
        "Night Order Share (%)": "{:.2f}%"
    }),
    use_container_width=True,
    hide_index=True
)

fig_city = px.bar(
    city_summary,
    x="city",
    y="GMV",
    title="GMV by City",
    text_auto=".2s"
)

st.plotly_chart(
    fig_city,
    use_container_width=True
)

# ==================================================
# 16. HOURLY ORDER TREND
# ==================================================

st.divider()
st.subheader("Hourly Order Trend")

hourly = filtered.groupby("hour").agg(
    Orders=("order_id", "nunique")
).reset_index()

fig_hour = px.bar(
    hourly,
    x="hour",
    y="Orders",
    title="Orders by Hour",
    labels={"hour": "Hour of Day"}
)

st.plotly_chart(
    fig_hour,
    use_container_width=True
)

# ==================================================
# 17. ON-TIME DELIVERY COMPARISON
# ==================================================

ontime_data = pd.DataFrame({
    "Period": ["Night", "Day"],
    "On-Time Delivery (%)": [
        night_on_time,
        day_on_time
    ]
})

fig_ontime = px.bar(
    ontime_data,
    x="Period",
    y="On-Time Delivery (%)",
    title="Night vs Day On-Time Delivery"
)

st.plotly_chart(
    fig_ontime,
    use_container_width=True
)

# ==================================================
# 18. EXPERIMENT ANALYSIS
# ==================================================

st.divider()
st.subheader("Free Delivery Experiment")

experiment = assignment.copy()

# Keep assigned users in the selected city/date scope
eligible_assignments = experiment[
    experiment["assigned_at"].notna()
    & (experiment["assigned_at"].dt.date <= end_date)
].copy()

if not eligible_assignments.empty:

    eligible_assignments = eligible_assignments.drop_duplicates(
        subset=["customer_id"],
        keep="first"
    )

    # Attach all assigned users, including those with zero orders
    experiment_orders = filtered.merge(
        eligible_assignments[
            ["customer_id", "experiment_group", "assigned_at"]
        ],
        on="customer_id",
        how="inner"
    )

    experiment_orders = experiment_orders[
        experiment_orders["created_at_ist"]
        >= experiment_orders["assigned_at"]
    ]

    night_by_user = experiment_orders[
        experiment_orders["time_period"] == "Night"
    ].groupby("customer_id").size()

    eligible_assignments["Night_Orders"] = (
        eligible_assignments["customer_id"]
        .map(night_by_user)
        .fillna(0)
    )

    experiment_summary = eligible_assignments.groupby(
        "experiment_group"
    ).agg(
        Assigned_Users=("customer_id", "nunique"),
        Total_Night_Orders=("Night_Orders", "sum"),
        Average_Night_Orders_Per_User=("Night_Orders", "mean")
    ).reset_index()

    st.dataframe(
        experiment_summary,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "This is a descriptive experiment summary. "
        "A causal lift and statistical significance require "
        "a verified randomization and analysis of the complete cohort."
    )

else:
    st.info("No eligible experiment assignments found.")

# ==================================================
# 19. DATA PREVIEW
# ==================================================

st.divider()
st.subheader("Data Preview")

st.dataframe(
    filtered.head(100),
    use_container_width=True
)

# Download filtered data
csv = filtered.to_csv(
    index=False
).encode("utf-8")

st.download_button(
    "Download Filtered Orders CSV",
    data=csv,
    file_name="Zippto_Filtered_Orders.csv",
    mime="text/csv"
)

# ==================================================
# 20. FOOTER
# ==================================================

st.divider()

st.caption(
    "Zippto Night Owl | Data Analytics Project | "
    "Provisional results: source CSV requires validation."
)
