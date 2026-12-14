"""Nassau Candy Profitability Dashboard

Run with:
    streamlit run app.py

Keep this file and the project CSV in the same folder. The app recognizes
Nassau_Candy_Final.csv or the uploaded dataset name DOC-20261208-WA0001..csv.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="Nassau Candy Profitability Dashboard",
    page_icon="🍬",
    layout="wide",
)


# -----------------------------------------------------------------------------
# Data loading and validation
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
KNOWN_CSV_NAMES = [
    "Nassau_Candy_Final.csv",
    "DOC-20261208-WA0001..csv",
    "DOC-20261208-WA0001.csv",
]
REQUIRED_COLUMNS = [
    "Order Date",
    "Product Name",
    "Division",
    "Sales",
    "Gross Profit",
    "Cost",
    "Units",
]
NUMERIC_COLUMNS = ["Sales", "Gross Profit", "Cost", "Units"]


def find_dataset_file():
    """Find a known CSV beside this app, or the only CSV in the folder."""
    for filename in KNOWN_CSV_NAMES:
        candidate = BASE_DIR / filename
        if candidate.exists():
            return candidate

    csv_files = sorted(BASE_DIR.glob("*.csv"))
    if len(csv_files) == 1:
        return csv_files[0]
    return None


def read_dataset(uploaded_file=None):
    """Read CSV with a fallback encoding for common Windows exports."""
    source = uploaded_file if uploaded_file is not None else find_dataset_file()
    if source is None:
        return None, None

    try:
        data = pd.read_csv(source, encoding="utf-8-sig")
    except UnicodeDecodeError:
        data = pd.read_csv(source, encoding="latin1")

    source_name = getattr(source, "name", str(source))
    return data, source_name


def money(value):
    return f"${value:,.2f}"


st.title("🍬 Nassau Candy Profitability Dashboard")
st.write("Product Line Profitability & Margin Performance Analysis")
st.caption("Interactive analysis of revenue, gross profit, margins, products and divisions.")
st.divider()

uploaded_csv = None
if find_dataset_file() is None:
    st.info("Place the project CSV in the same folder as app.py, or upload it below.")
    uploaded_csv = st.file_uploader("Upload Nassau Candy CSV dataset", type=["csv"])

try:
    df_raw, data_source_name = read_dataset(uploaded_csv)
except Exception as exc:
    st.error(f"Could not read the CSV file: {exc}")
    st.stop()

if df_raw is None:
    st.error(
        "Dataset not found. Keep the CSV in the same folder as app.py "
        "or upload the CSV using the uploader above."
    )
    st.stop()

missing_columns = [col for col in REQUIRED_COLUMNS if col not in df_raw.columns]
if missing_columns:
    st.error("The dataset is missing required columns: " + ", ".join(missing_columns))
    st.write("Available columns:", list(df_raw.columns))
    st.stop()

original_row_count = len(df_raw)
work_df = df_raw.copy()

# Parse dates and numeric columns safely.
work_df["Order Date"] = pd.to_datetime(work_df["Order Date"], errors="coerce")
for col in NUMERIC_COLUMNS:
    work_df[col] = pd.to_numeric(work_df[col], errors="coerce")

invalid_date_count = int(work_df["Order Date"].isna().sum())
invalid_numeric_count = int(work_df[NUMERIC_COLUMNS].isna().any(axis=1).sum())
zero_sales_count = int((work_df["Sales"] == 0).sum())
negative_sales_count = int((work_df["Sales"] < 0).sum())
negative_cost_count = int((work_df["Cost"] < 0).sum())
negative_units_count = int((work_df["Units"] < 0).sum())
negative_profit_rows = int((work_df["Gross Profit"] < 0).sum())

# A valid margin requires a valid date, numeric inputs and positive sales.
# Negative gross profit is retained because it represents a genuine loss.
valid_mask = (
    work_df["Order Date"].notna()
    & work_df[NUMERIC_COLUMNS].notna().all(axis=1)
    & (work_df["Sales"] > 0)
    & (work_df["Cost"] >= 0)
    & (work_df["Units"] >= 0)
)
analysis_df = work_df.loc[valid_mask].copy()

if analysis_df.empty:
    st.error("No usable records remain after data validation. Please check the date and numeric columns.")
    st.stop()

# Recalculate row-level margin from gross profit / sales so the filter does not
# rely on a possibly stale or incorrectly aggregated percentage column.
analysis_df["Calculated Gross Margin (%)"] = (
    analysis_df["Gross Profit"] / analysis_df["Sales"] * 100
)
analysis_df["Order Year"] = analysis_df["Order Date"].dt.year
analysis_df["Order Month"] = analysis_df["Order Date"].dt.to_period("M").dt.to_timestamp()
analysis_df["Division"] = analysis_df["Division"].fillna("Unknown").astype(str)
analysis_df["Product Name"] = analysis_df["Product Name"].fillna("Unknown Product").astype(str)

# If an imported Gross Margin (%) field exists, check it against the recalculated
# row margin and report discrepancies without using that field for calculations.
margin_mismatch_count = 0
if "Gross Margin (%)" in analysis_df.columns:
    imported_margin = pd.to_numeric(analysis_df["Gross Margin (%)"], errors="coerce")
    margin_mismatch_count = int(
        (imported_margin.sub(analysis_df["Calculated Gross Margin (%)"]).abs() > 0.05).sum()
    )

# -----------------------------------------------------------------------------
# Sidebar filters
# -----------------------------------------------------------------------------
st.sidebar.header("Dashboard Filters")
min_order_date = analysis_df["Order Date"].min().date()
max_order_date = analysis_df["Order Date"].max().date()
selected_dates = st.sidebar.date_input(
    "Select Order Date Range",
    value=(min_order_date, max_order_date),
    min_value=min_order_date,
    max_value=max_order_date,
)

divisions = ["All"] + sorted(analysis_df["Division"].dropna().unique().tolist())
selected_division = st.sidebar.selectbox("Select Division", divisions)

margin_min = float(analysis_df["Calculated Gross Margin (%)"].min())
margin_max = float(analysis_df["Calculated Gross Margin (%)"].max())
slider_min = float(min(0, margin_min))
slider_max = float(max(100, margin_max))
if slider_max <= slider_min:
    slider_max = slider_min + 1.0
margin_limit = st.sidebar.slider(
    "Minimum Gross Margin (%)",
    min_value=slider_min,
    max_value=slider_max,
    value=margin_min,
    step=0.5,
)
product_search = st.sidebar.text_input("Search Product")

# -----------------------------------------------------------------------------
# Apply filters and calculate KPIs
# -----------------------------------------------------------------------------
filtered_df = analysis_df.copy()
if isinstance(selected_dates, (tuple, list)) and len(selected_dates) == 2:
    start_date, end_date = selected_dates
else:
    # Streamlit can return a single date while the user is changing a range.
    start_date = end_date = selected_dates
if start_date > end_date:
    start_date, end_date = end_date, start_date
filtered_df = filtered_df[
    filtered_df["Order Date"].dt.date.between(start_date, end_date)
]

if selected_division != "All":
    filtered_df = filtered_df[filtered_df["Division"] == selected_division]

filtered_df = filtered_df[
    filtered_df["Calculated Gross Margin (%)"] >= margin_limit
]

if product_search.strip():
    filtered_df = filtered_df[
        filtered_df["Product Name"].str.contains(product_search.strip(), case=False, na=False)
    ]

st.caption(
    f"Data source: {Path(data_source_name).name} | "
    f"{len(filtered_df):,} records currently match the selected filters. "
    "KPIs below describe only these filtered, margin-qualified records."
)

st.subheader("Key Performance Indicators")
if filtered_df.empty:
    st.info("No records match the selected filters. Change the filters to view the dashboard.")
else:
    total_sales = float(filtered_df["Sales"].sum())
    total_profit = float(filtered_df["Gross Profit"].sum())
    total_cost = float(filtered_df["Cost"].sum())
    total_units = float(filtered_df["Units"].sum())
    # Weighted/aggregate margin: total gross profit divided by total sales.
    weighted_margin = (total_profit / total_sales * 100) if total_sales > 0 else 0.0

    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
    kpi1.metric("Total Revenue", money(total_sales))
    kpi2.metric("Total Gross Profit", money(total_profit))
    kpi3.metric("Total Cost", money(total_cost))
    kpi4.metric("Weighted Gross Margin", f"{weighted_margin:.2f}%")
    kpi5.metric("Total Units", f"{total_units:,.0f}")

    st.caption(
        "Weighted Gross Margin = Total Gross Profit ÷ Total Revenue × 100. "
        "It is not the simple average of row-level margin percentages."
    )

st.divider()

if not filtered_df.empty:
    # -------------------------------------------------------------------------
    # 1. Product profitability ranking
    # -------------------------------------------------------------------------
    st.header("1. Product Profitability Overview")
    product_data = (
        filtered_df.groupby("Product Name", as_index=True)
        .agg(
            Sales=("Sales", "sum"),
            Cost=("Cost", "sum"),
            **{"Gross Profit": ("Gross Profit", "sum")},
            Units=("Units", "sum"),
            Records=("Product Name", "size"),
        )
    )
    product_data["Gross Margin (%)"] = (
        product_data["Gross Profit"] / product_data["Sales"] * 100
    )
    product_data["Profit per Unit"] = product_data["Gross Profit"].div(
        product_data["Units"].replace(0, pd.NA)
    )
    product_data = product_data.sort_values("Gross Profit", ascending=False)

    prod_col1, prod_col2 = st.columns(2)
    with prod_col1:
        st.subheader("Top Products by Gross Profit")
        st.bar_chart(product_data["Gross Profit"].head(10))
    with prod_col2:
        st.subheader("Product Weighted Gross Margin")
        margin_ranking = product_data.sort_values("Gross Margin (%)", ascending=False)
        st.bar_chart(margin_ranking["Gross Margin (%)"])
    st.dataframe(product_data.style.format({
        "Sales": "${:,.2f}", "Cost": "${:,.2f}",
        "Gross Profit": "${:,.2f}", "Gross Margin (%)": "{:.2f}%",
        "Profit per Unit": "${:,.2f}",
    }), use_container_width=True)

    # -------------------------------------------------------------------------
    # 2. Division performance
    # -------------------------------------------------------------------------
    st.header("2. Division Performance Dashboard")
    division_data = (
        filtered_df.groupby("Division")
        .agg(
            Sales=("Sales", "sum"),
            Cost=("Cost", "sum"),
            **{"Gross Profit": ("Gross Profit", "sum")},
            Units=("Units", "sum"),
        )
    )
    division_data["Gross Margin (%)"] = (
        division_data["Gross Profit"] / division_data["Sales"] * 100
    )

    div_col1, div_col2 = st.columns(2)
    with div_col1:
        st.subheader("Revenue vs Gross Profit by Division")
        st.bar_chart(division_data[["Sales", "Gross Profit"]])
    with div_col2:
        st.subheader("Weighted Gross Margin by Division")
        st.bar_chart(division_data[["Gross Margin (%)"]])
    st.dataframe(division_data.style.format({
        "Sales": "${:,.2f}", "Cost": "${:,.2f}",
        "Gross Profit": "${:,.2f}", "Gross Margin (%)": "{:.2f}%",
    }), use_container_width=True)

    # -------------------------------------------------------------------------
    # 3. Cost / margin diagnostics and low-margin risks
    # -------------------------------------------------------------------------
    st.header("3. Cost vs Margin Diagnostics")
    diag_col1, diag_col2 = st.columns(2)
    with diag_col1:
        st.subheader("Cost vs Sales Analysis")
        st.scatter_chart(filtered_df, x="Cost", y="Sales", color="Division")
    with diag_col2:
        st.subheader("Product Margin Risk")
        risk_data = product_data[product_data["Gross Margin (%)"] < 30].sort_values(
            "Gross Margin (%)"
        )
        st.write("Products with weighted gross margin below 30%:")
        if risk_data.empty:
            st.success("No products below the 30% margin risk threshold in the current filters.")
        else:
            st.dataframe(risk_data[["Sales", "Gross Profit", "Gross Margin (%)"]], use_container_width=True)

    # -------------------------------------------------------------------------
    # 4. Profit concentration - positive-profit products only; losses separate
    # -------------------------------------------------------------------------
    st.header("4. Profit Concentration Analysis")
    positive_profit = product_data.loc[product_data["Gross Profit"] > 0, "Gross Profit"].sort_values(
        ascending=False
    )
    loss_products = product_data.loc[product_data["Gross Profit"] < 0, "Gross Profit"].sort_values()
    top_five_share = None

    pareto_col1, pareto_col2 = st.columns([2, 1])
    with pareto_col1:
        st.subheader("Positive Profit Contribution (Pareto Analysis)")
        if not positive_profit.empty and positive_profit.sum() > 0:
            cumulative_share = positive_profit.cumsum() / positive_profit.sum() * 100
            fig, ax = plt.subplots(figsize=(11, 5))
            positive_profit.plot(kind="bar", ax=ax, alpha=0.8, label="Gross Profit")
            ax.set_xlabel("Product Name")
            ax.set_ylabel("Gross Profit ($)")
            ax.set_title("Product-wise Positive Gross Profit")
            ax.tick_params(axis="x", labelrotation=75)
            ax2 = ax.twinx()
            ax2.plot(range(len(cumulative_share)), cumulative_share.values, marker="o", label="Cumulative share")
            ax2.set_ylabel("Cumulative Positive Profit (%)")
            ax2.set_ylim(0, 110)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)

            top_five_share = positive_profit.head(5).sum() / positive_profit.sum() * 100
            st.metric("Top 5 Products' Share of Positive Gross Profit", f"{top_five_share:.2f}%")
        else:
            st.info("There is no positive gross profit to include in the Pareto calculation for these filters.")

    with pareto_col2:
        st.subheader("Loss-Making Products")
        if loss_products.empty:
            st.success("No loss-making products in the current filtered dataset.")
        else:
            st.dataframe(loss_products.rename("Gross Profit ($)").to_frame(), use_container_width=True)

    # -------------------------------------------------------------------------
    # 5. Monthly trends and year-over-year comparison
    # -------------------------------------------------------------------------
    st.header("5. Monthly and Year-over-Year Trends")
    monthly_data = (
        filtered_df.groupby("Order Month")
        .agg(Sales=("Sales", "sum"), **{"Gross Profit": ("Gross Profit", "sum")})
        .sort_index()
    )
    yearly_data = (
        filtered_df.groupby("Order Year")
        .agg(Sales=("Sales", "sum"), **{"Gross Profit": ("Gross Profit", "sum")})
        .sort_index()
    )
    yearly_data["Gross Margin (%)"] = yearly_data["Gross Profit"] / yearly_data["Sales"] * 100
    yearly_data["Sales YoY Change (%)"] = yearly_data["Sales"].pct_change() * 100
    yearly_data["Profit YoY Change (%)"] = yearly_data["Gross Profit"].pct_change() * 100

    trend_col1, trend_col2 = st.columns(2)
    with trend_col1:
        st.subheader("Monthly Revenue and Gross Profit")
        st.line_chart(monthly_data[["Sales", "Gross Profit"]])
    with trend_col2:
        st.subheader("Year-over-Year Revenue and Gross Profit")
        st.bar_chart(yearly_data[["Sales", "Gross Profit"]])

    st.caption(
        "Year-over-year totals use the currently selected date range. For a full-year comparison, "
        "select January through December for both years."
    )
    st.write("Year-over-Year Summary")
    st.dataframe(yearly_data.style.format({
        "Sales": "${:,.2f}", "Gross Profit": "${:,.2f}",
        "Gross Margin (%)": "{:.2f}%", "Sales YoY Change (%)": "{:.2f}%",
        "Profit YoY Change (%)": "{:.2f}%",
    }), use_container_width=True)
    if len(yearly_data) < 2:
        st.info("Year-over-year growth requires at least two years of records in the selected filters.")

    # -------------------------------------------------------------------------
    # 6. Practical business recommendations
    # -------------------------------------------------------------------------
    st.header("6. Business Recommendations")
    recommendations = []
    if not risk_data.empty:
        low_margin_names = ", ".join(risk_data.head(3).index.astype(str).tolist())
        recommendations.append(
            f"Review pricing, supplier terms and operating costs for low-margin products, beginning with: {low_margin_names}."
        )
    if not positive_profit.empty:
        top_product = positive_profit.index[0]
        recommendations.append(
            f"Protect availability and monitor demand for the highest gross-profit contributor: {top_product}."
        )
        if top_five_share is not None and top_five_share >= 50:
            recommendations.append(
                f"Profit is concentrated: the top five products generate {top_five_share:.1f}% of positive gross profit. Reduce dependency by developing other profitable products."
            )
    if not loss_products.empty:
        recommendations.append(
            "Investigate loss-making products separately; review their pricing, purchase cost and distribution expenses before increasing sales volume."
        )
    if not division_data.empty:
        weakest_division = division_data["Gross Margin (%)"].idxmin()
        recommendations.append(
            f"Compare cost and pricing practices in the {weakest_division} division, which has the lowest weighted gross margin in the current filters."
        )
    if not recommendations:
        recommendations.append(
            "Continue monitoring product margins and division results; the current filtered data does not show a specific low-margin or loss-making product."
        )
    for recommendation in recommendations:
        st.markdown(f"- {recommendation}")

    # -------------------------------------------------------------------------
    # 7. Downloadable filtered report and detailed records
    # -------------------------------------------------------------------------
    st.divider()
    st.header("7. Download Filtered Report")
    export_df = filtered_df.drop(columns=["Order Year", "Order Month"], errors="ignore").copy()
    export_csv = export_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="Download Filtered Dataset (CSV)",
        data=export_csv,
        file_name="Nassau_Candy_Filtered_Report.csv",
        mime="text/csv",
    )
    st.subheader("Filtered Dataset")
    st.dataframe(export_df, use_container_width=True)

else:
    st.warning("Dashboard charts and recommendations are hidden until at least one record matches the filters.")
    empty_csv = filtered_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Download Empty Filter Result (CSV)",
        data=empty_csv,
        file_name="Nassau_Candy_Filtered_Report.csv",
        mime="text/csv",
    )

# -----------------------------------------------------------------------------
# Data quality report
# -----------------------------------------------------------------------------
st.divider()
with st.expander("Data Quality Checks and Validation Summary"):
    st.write(f"Original dataset rows: **{original_row_count:,}**")
    st.write(f"Rows available for analysis after validation: **{len(analysis_df):,}**")
    quality_summary = pd.DataFrame(
        {
            "Check": [
                "Missing required columns",
                "Rows with invalid Order Date",
                "Rows with missing/invalid numeric inputs",
                "Rows with zero Sales",
                "Rows with negative Sales",
                "Rows with negative Cost",
                "Rows with negative Units",
                "Rows with negative Gross Profit (loss rows)",
                "Rows where imported margin differs from recalculated margin by more than 0.05 percentage points",
            ],
            "Count": [
                0,
                invalid_date_count,
                invalid_numeric_count,
                zero_sales_count,
                negative_sales_count,
                negative_cost_count,
                negative_units_count,
                negative_profit_rows,
                margin_mismatch_count,
            ],
        }
    )
    st.dataframe(quality_summary, use_container_width=True, hide_index=True)
    st.caption(
        "Invalid dates, missing/invalid numeric inputs, non-positive sales, negative costs "
        "and negative units are excluded from the main analysis. Negative gross profit is "
        "retained and reported separately because it represents a loss, not a missing value."
    )

st.success("Nassau Candy Dashboard Loaded Successfully!")
