
import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path

# --------------------------------------------------
# PAGE SETTINGS
# --------------------------------------------------

st.set_page_config(
    page_title="Zippto Night Owl Dashboard",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Night Delivery Performance | Business Analytics Project")

# --------------------------------------------------
# FILE PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).parent

ORDERS_FILE = BASE_DIR / "Zippto_Final_Orders.csv"
RIDER_FILE = BASE_DIR / "cost_rider_by_hour.csv"
STORES_FILE = BASE_DIR / "stores.csv"
ASSIGNMENT_FILE = BASE_DIR / "experiment_assignment.csv"
COST_FILE = BASE_DIR / "cost_sheet.json"

PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0
GROSS_MARGIN = 0.22

# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

@st.cache_data
def load_data():

    orders = pd.read_csv(
        ORDERS_FILE,
        engine="python",
        on_bad_lines="skip"
    )

    riders = pd.read_csv(RIDER_FILE)
    stores = pd.read_csv(STORES_FILE)
    assignment = pd.read_csv(ASSIGNMENT_FILE)

    with open(COST_FILE, "r") as f:
        cost_data = json.load(f)

    # Clean column names
    for df in [orders, riders, stores, assignment]:
        df.columns = df.columns.str.strip()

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
        "gmv",
        "discount",
        "delivery_fee",
        "promised_minutes",
        "delivered_minutes"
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
        subset=["order_id", "created_at_ist", "gmv"]
    )

    # Remove duplicate orders
    orders = orders.drop_duplicates(
        subset=["order_id"],
        keep="first"
    )

    # Keep delivered, non-test orders
    orders = orders[
        (orders["status"].astype(str).str.upper() == "DELIVERED")
        & (
            orders["is_test"]
            .astype(str)
            .str.lower()
            .isin(["false", "0", "no"])
        )
    ].copy()

    # Derive order hour and date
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

    # Check missing rider costs
    missing_rider_cost = orders["rider_cost_per_order"].isna().sum()

    if missing_rider_cost > 0:
        raise ValueError(
            f"{missing_rider_cost} orders have no matching rider cost. "
            "Check cost_rider_by_hour.csv before trusting margin results."
        )

    # Unit economics
    orders["net_revenue"] = (
        GROSS_MARGIN * (orders["gmv"] - orders["discount"])
        + orders["delivery_fee"]
    )

    orders["packaging_cost"] = PACKAGING_COST

    orders["contribution_before_store_cost"] = (
        orders["net_revenue"]
        - orders["rider_cost_per_order"]
        - orders["packaging_cost"]
    )

    # Store data
    stores["night_enabled_clean"] = (
        stores["night_enabled"]
        .astype(str)
        .str.lower()
        .isin(["1", "true", "yes"])
    )

    return orders, riders, stores, assignment, cost_data


# --------------------------------------------------
# LOAD WITH ERROR HANDLING
# --------------------------------------------------

try:
    orders, riders, stores, assignment, cost_data = load_data()

except Exception as e:
    st.error(f"Unable to load project data: {e}")
    st.stop()


# --------------------------------------------------
# DATA QUALITY NOTICE
# --------------------------------------------------

st.warning(
    "Provisional dashboard: malformed CSV rows are skipped during loading. "
    "Some orders may be missing, so validate the source data before final submission."
)

st.caption(
    f"Loaded delivered, non-test, unique orders: {len(orders):,}"
)

# --------------------------------------------------
# FILTERS
# --------------------------------------------------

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
    st.info("Please select a start date and an end date.")
    st.stop()

start_date, end_date = date_range

# Filter orders
filtered = orders[
    orders["city"].isin(selected_cities)
    & (orders["order_date"] >= start_date)
    & (orders["order_date"] <= end_date)
].copy()

if filtered.empty:
    st.warning("No orders found for the selected filters.")
    st.stop()


# --------------------------------------------------
# NIGHT STORE COST
# --------------------------------------------------

selected_stores = stores[
    stores["night_enabled_clean"]
    & stores["city"].isin(selected_cities)
]

number_of_night_stores = selected_stores["store_id"].nunique()

number_of_calendar_nights = (
    pd.Timestamp(end_date) - pd.Timestamp(start_date)
).days + 1

total_night_store_cost = (
    number_of_night_stores
    * number_of_calendar_nights
    * NIGHT_STORE_COST
)

# --------------------------------------------------
# MAIN KPI CALCULATIONS
# --------------------------------------------------

total_orders = len(filtered)

total_gmv = filtered["gmv"].sum()

total_discount = filtered["discount"].sum()

net_gmv = total_gmv - total_discount

average_order_value = (
    total_gmv / total_orders
    if total_orders else 0
)

total_net_revenue = filtered["net_revenue"].sum()

total_contribution_before_store_cost = (
    filtered["contribution_before_store_cost"].sum()
)

night_orders = filtered[
    filtered["time_period"] == "Night"
]

day_orders = filtered[
    filtered["time_period"] == "Day"
]

night_order_count = len(night_orders)
day_order_count = len(day_orders)

night_order_share = (
    night_order_count / total_orders * 100
    if total_orders else 0
)

# DAX-equivalent logic:
# If Night is included in the current filter context,
# subtract total night-store cost.

includes_night = filtered["time_period"].eq("Night").any()

applicable_night_cost = (
    total_night_store_cost if includes_night else 0
)

final_contribution = (
    total_contribution_before_store_cost
    - applicable_night_cost
)

contribution_margin_per_order = (
    final_contribution / total_orders
    if total_orders else 0
)

# --------------------------------------------------
# ON-TIME DELIVERY
# --------------------------------------------------

filtered["is_on_time"] = (
    filtered["delivered_minutes"]
    <= filtered["promised_minutes"]
)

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

# --------------------------------------------------
# REPEAT CUSTOMER RATE
# --------------------------------------------------

customer_order_counts = filtered.groupby(
    "customer_id"
)["order_id"].nunique()

total_customers = len(customer_order_counts)

repeat_customers = (
    customer_order_counts[customer_order_counts > 1].count()
)

repeat_rate = (
    repeat_customers / total_customers * 100
    if total_customers else 0
)

# Night repeat customer rate
night_customer_counts = night_orders.groupby(
    "customer_id"
)["order_id"].nunique()

night_customers = len(night_customer_counts)

night_repeat_customers = (
    night_customer_counts[night_customer_counts > 1].count()
)

night_repeat_rate = (
    night_repeat_customers / night_customers * 100
    if night_customers else 0
)

# --------------------------------------------------
# KPI DISPLAY
# --------------------------------------------------

st.subheader("Business Performance")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Total GMV", f"₹{total_gmv:,.0f}")
c3.metric("Average Order Value", f"₹{average_order_value:,.2f}")
c4.metric("Net Revenue", f"₹{total_net_revenue:,.0f}")

c5, c6, c7, c8 = st.columns(4)

c5.metric(
    "Contribution Margin",
    f"₹{final_contribution:,.0f}"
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
c11.metric("Repeat Customer Rate", f"{repeat_rate:.2f}%")

st.divider()

# --------------------------------------------------
# UNIT ECONOMICS
# --------------------------------------------------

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
        filtered["rider_cost_per_order"].sum(),
        total_orders * PACKAGING_COST,
        total_contribution_before_store_cost,
        applicable_night_cost,
        final_contribution
    ]
})

st.dataframe(
    unit_economics.style.format({"Amount (₹)": "₹{:,.2f}"}),
    use_container_width=True,
    hide_index=True
)

st.caption(
    f"Night-store cost assumption: {number_of_night_stores} enabled stores × "
    f"{number_of_calendar_nights} calendar nights × ₹{NIGHT_STORE_COST:,.0f}."
)

# --------------------------------------------------
# NIGHT VS DAY COMPARISON
# --------------------------------------------------

st.subheader("Night vs Day Performance")

def period_metrics(data):

    count = len(data)

    if count == 0:
        return {
            "Orders": 0,
            "AOV": 0,
            "On-Time Delivery": 0,
            "Contribution Before Store Cost per Order": 0
        }

    return {
        "Orders": count,
        "AOV": data["gmv"].mean(),
        "On-Time Delivery": data["is_on_time"].mean() * 100,
        "Contribution Before Store Cost per Order":
            data["contribution_before_store_cost"].mean()
    }


comparison = pd.DataFrame({
    "Night": period_metrics(night_orders),
    "Day": period_metrics(day_orders)
}).T

st.dataframe(
    comparison.style.format({
        "Orders": "{:,.0f}",
        "AOV": "₹{:,.2f}",
        "On-Time Delivery": "{:.2f}%",
        "Contribution Before Store Cost per Order": "₹{:,.2f}"
    }),
    use_container_width=True
)

# --------------------------------------------------
# CITY PERFORMANCE
# --------------------------------------------------

st.subheader("City Performance")

city_summary = filtered.groupby("city").agg(
    Orders=("order_id", "nunique"),
    GMV=("gmv", "sum"),
    Net_Revenue=("net_revenue", "sum"),
    Night_Orders=("time_period", lambda x: (x == "Night").sum())
).reset_index()

city_summary["Night Order Share (%)"] = (
    city_summary["Night_Orders"]
    / city_summary["Orders"] * 100
)

st.dataframe(
    city_summary.style.format({
        "GMV": "₹{:,.2f}",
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

st.plotly_chart(fig_city, use_container_width=True)

# --------------------------------------------------
# HOURLY ORDER TREND
# --------------------------------------------------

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

st.plotly_chart(fig_hour, use_container_width=True)

# --------------------------------------------------
# NIGHT VS DAY ON-TIME CHART
# --------------------------------------------------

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

st.plotly_chart(fig_ontime, use_container_width=True)

# --------------------------------------------------
# EXPERIMENT ANALYSIS
# --------------------------------------------------

st.subheader("Free Delivery Experiment")

experiment_orders = filtered.merge(
    assignment[["customer_id", "experiment_group", "assigned_at"]],
    on="customer_id",
    how="inner"
)

experiment_orders = experiment_orders[
    experiment_orders["created_at_ist"]
    >= experiment_orders["assigned_at"]
]

if not experiment_orders.empty:

    assigned_users = assignment[
        assignment["customer_id"].isin(
            experiment_orders["customer_id"].unique()
        )
    ][["customer_id", "experiment_group"]].drop_duplicates()

    orders_per_user = experiment_orders.groupby(
        "customer_id"
    ).agg(
        Night_Orders=(
            "time_period",
            lambda x: (x == "Night").sum()
        )
    ).reset_index()

    user_results = assigned_users.merge(
        orders_per_user,
        on="customer_id",
        how="left"
    )

    user_results["Night_Orders"] = (
        user_results["Night_Orders"].fillna(0)
    )

    experiment_summary = user_results.groupby(
        "experiment_group"
    ).agg(
        Assigned_Users=("customer_id", "nunique"),
        Total_Night_Orders=("Night_Orders", "sum")
    ).reset_index()

    experiment_summary["Night Orders per Assigned User"] = (
        experiment_summary["Total_Night_Orders"]
        / experiment_summary["Assigned_Users"]
    )

    st.dataframe(
        experiment_summary,
        use_container_width=True,
        hide_index=True
    )

    group_means = experiment_summary.set_index(
        "experiment_group"
    )["Night Orders per Assigned User"]

    st.caption(
        "Compare the free-delivery and control group names in the table. "
        "Confirm group labels before interpreting lift."
    )

else:
    st.info("No experiment orders found for the selected date and city filters.")

# --------------------------------------------------
# DATA PREVIEW AND DOWNLOAD
# --------------------------------------------------

st.divider()

st.subheader("Data Preview")

st.dataframe(
    filtered.head(100),
    use_container_width=True
)

csv = filtered.to_csv(index=False).encode("utf-8")

st.download_button(
    label="Download Filtered Orders CSV",
    data=csv,
    file_name="Zippto_Filtered_Orders.csv",
    mime="text/csv"
)

# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Zippto Night Owl | Data Analytics Project | "
    "Results are provisional while malformed CSV rows are skipped."
)
