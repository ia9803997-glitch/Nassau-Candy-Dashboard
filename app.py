
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

st.set_page_config(
    page_title="Nassau Candy Profitability Dashboard",
    page_icon="🍬",
    layout="wide"
)

# Load project dataset
df = pd.read_csv("Nassau_Candy_Final.csv")

# Prepare data
df["Order Date"] = pd.to_datetime(
    df["Order Date"], errors="coerce"
)

numeric_columns = [
    "Sales", "Gross Profit", "Cost", "Units",
    "Gross Margin (%)", "Profit per Unit"
]

for col in numeric_columns:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

# Dashboard title
st.title("🍬 Nassau Candy Profitability Dashboard")
st.write("Product Line Profitability & Margin Performance Analysis")

st.divider()

# Sidebar filters
st.sidebar.header("Dashboard Filters")

start_date = df["Order Date"].min().date()
end_date = df["Order Date"].max().date()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(start_date, end_date)
)

division_list = ["All"] + sorted(
    df["Division"].dropna().unique().tolist()
)

selected_division = st.sidebar.selectbox(
    "Select Division",
    division_list
)

min_margin = float(df["Gross Margin (%)"].min())
max_margin = float(df["Gross Margin (%)"].max())

margin_limit = st.sidebar.slider(
    "Minimum Gross Margin (%)",
    min_value=min_margin,
    max_value=max_margin,
    value=min_margin
)

product_search = st.sidebar.text_input(
    "Search Product"
)

# Apply filters
filtered_df = df.copy()

if len(date_range) == 2:
    filtered_df = filtered_df[
        (filtered_df["Order Date"].dt.date >= date_range[0]) &
        (filtered_df["Order Date"].dt.date <= date_range[1])
    ]

if selected_division != "All":
    filtered_df = filtered_df[
        filtered_df["Division"] == selected_division
    ]

filtered_df = filtered_df[
    filtered_df["Gross Margin (%)"] >= margin_limit
]

if product_search:
    filtered_df = filtered_df[
        filtered_df["Product Name"].str.contains(
            product_search, case=False, na=False
        )
    ]

# KPI section
st.subheader("Key Performance Indicators")

col1, col2, col3, col4 = st.columns(4)

total_sales = filtered_df["Sales"].sum()
total_profit = filtered_df["Gross Profit"].sum()
total_cost = filtered_df["Cost"].sum()
average_margin = filtered_df["Gross Margin (%)"].mean()

col1.metric("Total Revenue", f"${total_sales:,.2f}")
col2.metric("Total Gross Profit", f"${total_profit:,.2f}")
col3.metric("Total Cost", f"${total_cost:,.2f}")
col4.metric("Average Gross Margin", f"{average_margin:.2f}%")

st.divider()

# Product Profitability Overview
st.header("1. Product Profitability Overview")

product_data = (
    filtered_df.groupby("Product Name")
    .agg({
        "Sales": "sum",
        "Gross Profit": "sum",
        "Gross Margin (%)": "mean"
    })
    .sort_values("Gross Margin (%)", ascending=False)
)

st.subheader("Product-Level Margin Leaderboard")
st.bar_chart(product_data["Gross Margin (%)"])

st.subheader("Profit Contribution by Product")
st.bar_chart(
    filtered_df.groupby("Product Name")["Gross Profit"].sum()
    .sort_values(ascending=False)
)

st.dataframe(product_data, use_container_width=True)

# Division Performance
st.header("2. Division Performance Dashboard")

division_data = filtered_df.groupby("Division").agg({
    "Sales": "sum",
    "Gross Profit": "sum",
    "Gross Margin (%)": "mean"
})

st.subheader("Revenue vs Profit Comparison")
st.bar_chart(division_data[["Sales", "Gross Profit"]])

st.subheader("Margin Distribution by Division")
st.bar_chart(division_data["Gross Margin (%)"])

# Cost vs Margin Diagnostics
st.header("3. Cost vs Margin Diagnostics")

st.subheader("Cost vs Sales Analysis")

st.scatter_chart(
    filtered_df,
    x="Cost",
    y="Sales"
)

st.subheader("Margin Risk Flags")

risk_data = filtered_df[
    filtered_df["Gross Margin (%)"] < 30
]

st.write("Products with Gross Margin below 30%")

st.dataframe(
    risk_data[[
        "Product Name", "Sales",
        "Gross Profit", "Cost", "Gross Margin (%)"
    ]],
    use_container_width=True
)

# Profit Concentration Analysis
st.header("4. Profit Concentration Analysis")

profit_data = (
    filtered_df.groupby("Product Name")["Gross Profit"]
    .sum()
    .sort_values(ascending=False)
)

if len(profit_data) > 0 and profit_data.sum() != 0:

    cumulative_profit = (
        profit_data.cumsum() / profit_data.sum()
    ) * 100

    pareto_data = pd.DataFrame({
        "Gross Profit": profit_data,
        "Cumulative Profit (%)": cumulative_profit
    })

    st.subheader("Product Profit Pareto Analysis")

    fig, ax = plt.subplots(figsize=(12, 5))

    profit_data.plot(
        kind="bar", ax=ax, alpha=0.7
    )

    ax.set_title("Product-wise Gross Profit")
    ax.set_xlabel("Product Name")
    ax.set_ylabel("Gross Profit")
    plt.xticks(rotation=90)
    plt.tight_layout()

    st.pyplot(fig)

    st.subheader("Dependency Indicators")
    st.write(
        "Top 5 products' contribution to total gross profit:"
    )

    top_five_share = (
        profit_data.head(5).sum() /
        profit_data.sum()
    ) * 100

    st.metric(
        "Top 5 Products Profit Contribution",
        f"{top_five_share:.2f}%"
    )

    st.dataframe(pareto_data)

# Final data
st.divider()
st.header("Filtered Dataset")
st.dataframe(filtered_df, use_container_width=True)

st.success("Nassau Candy Dashboard Loaded Successfully!")
