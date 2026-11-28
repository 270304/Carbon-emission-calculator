"""Eco AI — a personal carbon footprint tracker built with Streamlit."""

from datetime import date

import pandas as pd
import streamlit as st

import db
from calculator import FACTOR_NOTES, FACTORS, compute

INDIA_PER_CAPITA_KG_DAY = 5.3
CATEGORY_ICONS = {
    "Transport": "🚲",
    "Food": "🥗",
    "Home energy": "⚡",
    "Waste": "♻️",
}
CATEGORY_COLORS = {
    "Transport": "#23845b",
    "Food": "#83b879",
    "Home energy": "#e4b85c",
    "Waste": "#6aa8a0",
}
CATEGORY_TIPS = {
    "Transport": "Try replacing a few solo car or two-wheeler trips with public transit, carpooling, cycling, or walking.",
    "Food": "Plan meals to avoid food waste, and try swapping a few high-impact meat meals for plant-forward options.",
    "Home energy": "Reduce AC use where practical, switch off standby loads, and choose efficient appliances or renewable electricity.",
    "Waste": "Separate recyclables and compost food scraps. Buying only what you need is often the easiest waste reduction.",
}
SDG_CARDS = [
    ("SDG 13 · CLIMATE ACTION", "Measure and reduce emissions", "Tracking your footprint can help you make more climate-conscious everyday choices."),
    ("SDG 12 · RESPONSIBLE CONSUMPTION", "Make resources count", "Food and waste tracking can support thoughtful purchasing and less waste."),
    ("SDG 11 · SUSTAINABLE CITIES", "Choose lower-carbon mobility", "Comparing travel choices can help make lower-emission trips part of your routine."),
]

st.set_page_config(page_title="Eco AI | Carbon tracker", page_icon="🌿", layout="wide")
db.init()

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
      :root { --ink:#173b2c; --green:#23845b; --mint:#eaf5ee; --muted:#6d8175; --line:#dfeae1; }
      .stApp { background:linear-gradient(180deg,#f5faf5 0%,#fbfcfa 48%,#f4f8f4 100%); color:var(--ink); }
      h1,h2,h3,[data-testid="stMetricValue"] { font-family:'Manrope',sans-serif; }
      .block-container { max-width:1320px; padding-top:2rem; padding-bottom:3rem; }
      .hero { position:relative; overflow:hidden; padding:2rem 2.2rem; border:1px solid #dcebe0; border-radius:24px; background:linear-gradient(115deg,#e7f4e9,#f4f9ef 62%,#e6f2e7); margin-bottom:1.35rem; }
      .hero:after { content:'🌿'; position:absolute; right:3%; top:8%; font-size:clamp(4rem,9vw,8rem); opacity:.12; }
      .eyebrow { color:#39815e; text-transform:uppercase; font-weight:800; letter-spacing:.12em; font-size:.72rem; }
      .hero h1 { font-size:clamp(2rem,4vw,3rem); margin:.35rem 0 .45rem; color:#173b2c; }
      .hero p { color:#62786a; margin:0; font-size:1.05rem; max-width:680px; }
      div[data-testid="stMetric"] { height:174px; min-height:174px; box-sizing:border-box; display:flex; flex-direction:column; justify-content:space-between; background:#fff; border:1px solid var(--line); border-radius:18px; padding:1.05rem 1.15rem; box-shadow:0 5px 18px #1b432108; }
      div[data-testid="stMetricLabel"] { color:#64796c; min-height:28px; }
      div[data-testid="stMetricValue"] { color:#173b2c; }
      div[data-testid="stMetricDelta"] { min-height:28px; white-space:nowrap; }
      .insight-card,.sdg-card { background:#fff; border:1px solid var(--line); border-radius:16px; padding:1.15rem; min-height:130px; box-shadow:0 4px 16px #1b432108; }
      .insight-card strong,.sdg-card strong { display:block; color:#173b2c; margin:.35rem 0; }
      .insight-card span,.sdg-card span { color:#718176; font-size:.9rem; }
      .sdg-number { font-weight:800; color:#23845b; font-size:.73rem; letter-spacing:.04em; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button { background:#23845b; border-color:#23845b; border-radius:10px; }
      div.stButton > button:hover, div.stFormSubmitButton > button:hover { background:#176b47; border-color:#176b47; color:white; }
      [data-testid="stTabs"] button { font-weight:600; }
      @media (max-width:640px) { .block-container { padding:1rem 1rem 2rem; } .hero { padding:1.35rem; border-radius:18px; } .hero:after { right:2%; top:3%; } div[data-testid="stMetric"] { height:150px; min-height:150px; } }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("## 🌿 Eco AI")
    st.caption("Small steps. Lighter footprint.")
    st.divider()
    st.subheader("Your daily benchmark")
    target = st.number_input(
        "Daily target (kg CO₂e)", min_value=0.5, max_value=50.0,
        value=INDIA_PER_CAPITA_KG_DAY, step=0.5,
    )
    st.caption("Default is an approximate India per-capita benchmark, not a personal allowance.")
    with st.expander("About the estimates"):
        st.caption(FACTOR_NOTES)
        st.caption("Emission factors are indicative estimates and should be validated against local, primary sources.")

st.markdown(
    "<div class='hero'><div class='eyebrow'>Your climate impact, made actionable</div>"
    "<h1>Eco AI — Personal Carbon Tracker</h1>"
    "<p>Track travel, electricity, food, and waste. Understand your footprint and find a practical next step.</p></div>",
    unsafe_allow_html=True,
)


def render_sdg_cards() -> None:
    """Show directional SDG connections without presenting them as certified impact."""
    columns = st.columns(3)
    for column, (number, title, description) in zip(columns, SDG_CARDS):
        column.markdown(
            f"<div class='sdg-card'><div class='sdg-number'>{number}</div>"
            f"<strong>{title}</strong><span>{description}</span></div>",
            unsafe_allow_html=True,
        )


def render_category_pie(data: pd.DataFrame) -> None:
    """Render category totals as a pastel-green palette pie chart."""
    if data.empty or float(data["co2e_kg"].sum()) <= 0:
        st.info("No measurable emissions recorded for this period yet.")
        return
    totals = data.groupby("category", as_index=False)["co2e_kg"].sum()
    pie_spec = {
        "mark": {"type": "arc", "outerRadius": 118, "stroke": "#ffffff", "strokeWidth": 3},
        "encoding": {
            "theta": {"field": "co2e_kg", "type": "quantitative"},
            "color": {
                "field": "category", "type": "nominal",
                "scale": {"domain": list(CATEGORY_COLORS), "range": list(CATEGORY_COLORS.values())},
                "legend": {"orient": "bottom", "title": None},
            },
            "tooltip": [
                {"field": "category", "type": "nominal", "title": "Category"},
                {"field": "co2e_kg", "type": "quantitative", "title": "kg CO₂e", "format": ".2f"},
            ],
        },
        "view": {"stroke": None},
    }
    st.vega_lite_chart(totals, pie_spec, use_container_width=True)


def render_daily_line(data: pd.DataFrame, period: pd.Period) -> None:
    """Render daily total emissions for the selected month."""
    month_dates = pd.date_range(period.start_time.normalize(), period.end_time.normalize(), freq="D")
    daily = data.groupby(data["date"].dt.normalize())["co2e_kg"].sum()
    trend = pd.DataFrame({"Daily emissions (kg CO₂e)": daily.reindex(month_dates, fill_value=0)})
    trend.index.name = "Date"
    st.line_chart(trend, use_container_width=True, height=280, color="#23845b")


def render_stacked_columns(data: pd.DataFrame, period: pd.Period) -> None:
    """Render daily emissions as stacked columns, split by category."""
    month_dates = pd.date_range(period.start_time.normalize(), period.end_time.normalize(), freq="D")
    if data.empty or float(data["co2e_kg"].sum()) <= 0:
        st.info("No measurable emissions recorded for this period yet.")
        return
    daily_category = (
        data.groupby([data["date"].dt.normalize(), "category"])["co2e_kg"]
        .sum()
        .unstack("category", fill_value=0)
        .reindex(month_dates, fill_value=0)
    )
    daily_category.index.name = "Date"
    for category in CATEGORY_COLORS:
        if category not in daily_category.columns:
            daily_category[category] = 0.0
    daily_category = daily_category[list(CATEGORY_COLORS)]
    long_data = daily_category.reset_index().melt(
        id_vars="Date", var_name="Category", value_name="Emissions (kg CO₂e)"
    )
    stacked_spec = {
        "mark": {"type": "bar", "cornerRadiusTopLeft": 2, "cornerRadiusTopRight": 2},
        "encoding": {
            "x": {"field": "Date", "type": "temporal", "timeUnit": "yearmonthdate", "title": "Date", "axis": {"labelAngle": -35}},
            "y": {"field": "Emissions (kg CO₂e)", "type": "quantitative", "title": "kg CO₂e", "stack": "zero"},
            "color": {
                "field": "Category", "type": "nominal",
                "scale": {"domain": list(CATEGORY_COLORS), "range": list(CATEGORY_COLORS.values())},
                "legend": {"orient": "bottom", "title": None},
            },
            "tooltip": [
                {"field": "Date", "type": "temporal", "title": "Date", "format": "%b %d"},
                {"field": "Category", "type": "nominal"},
                {"field": "Emissions (kg CO₂e)", "type": "quantitative", "format": ".2f"},
            ],
        },
        "height": 280,
        "view": {"stroke": None},
    }
    st.vega_lite_chart(long_data, stacked_spec, use_container_width=True)


tab_dashboard, tab_calculator, tab_insights, tab_history = st.tabs(
    ["📊  Dashboard", "🧮  Carbon calculator", "💡  Insights & reports", "🗂  Activity history"]
)

with tab_calculator:
    st.subheader("Log an activity")
    st.caption("Choose a category to track transport, electricity and home energy, meals, or waste.")
    with st.form("log_form", clear_on_submit=True):
        category = st.selectbox(
            "What would you like to track?", list(FACTORS),
            format_func=lambda item: f"{CATEGORY_ICONS.get(item, '🌱')}  {item}",
        )
        activity = st.selectbox("Activity", list(FACTORS[category]))
        unit, factor = FACTORS[category][activity]
        left, right = st.columns(2)
        when = left.date_input("Activity date", value=date.today(), max_value=date.today())
        quantity = right.number_input(f"Amount ({unit})", min_value=0.0, value=1.0, step=0.5)
        note = st.text_input("Note (optional)", placeholder="e.g. commute, monthly electricity bill")
        estimated_emissions = compute(category, activity, quantity)
        st.caption(f"Estimated emissions: **{estimated_emissions:.2f} kg CO₂e** · indicative factor: {factor:g} kg CO₂e per {unit}")
        submitted = st.form_submit_button("Add to my footprint", type="primary", use_container_width=True)
    if submitted:
        if quantity <= 0:
            st.warning("Enter an amount greater than zero.")
        else:
            db.add_entry(when, category, activity, quantity, unit, estimated_emissions, note.strip())
            st.success(f"Added {estimated_emissions:.2f} kg CO₂e from {activity}.")

entries = db.load()
if not entries.empty:
    entries = entries.copy()
    entries["month"] = entries["date"].dt.to_period("M")
    month_options = sorted(entries["month"].unique(), reverse=True)

with tab_dashboard:
    if entries.empty:
        st.info("Your dashboard is ready when you are. Add an activity to see your footprint, trends, and recommendations.")
        st.markdown("**Start with any of these:** transportation · electricity & home energy · food · waste")
        st.subheader("Your footprint at a glance")
        empty_cols = st.columns(3)
        for column, label in zip(empty_cols, ["Monthly footprint", "Daily average", "Sustainability score"]):
            column.metric(label, "—")
    else:
        selected_month = st.selectbox(
            "Reporting month", month_options,
            format_func=lambda month: month.strftime("%B %Y"),
            key="dashboard_month",
        )
        month_view = entries[entries["month"] == selected_month].copy()
        is_current_month = selected_month == pd.Period(date.today(), freq="M")
        elapsed_days = min(date.today().day, selected_month.days_in_month) if is_current_month else selected_month.days_in_month
        total = float(month_view["co2e_kg"].sum())
        daily_average = total / max(elapsed_days, 1)
        score = max(0, min(100, round(100 * (1 - daily_average / (2 * target)))))
        score_label = "On track" if daily_average <= target else "Room to improve"

        st.subheader("Your footprint at a glance")
        k1, k2, k3 = st.columns(3, gap="medium")
        k1.metric("Monthly footprint", f"{total:,.1f} kg", help="Sum of logged emissions in the selected month.")
        k2.metric("Daily average", f"{daily_average:.1f} kg", delta=f"{daily_average - target:+.1f} vs target", delta_color="inverse")
        k3.metric("Sustainability score", f"{score}/100", help="An indicative progress score based on your average versus the daily benchmark.")
        st.caption(f"Score status: **{score_label}** · {len(month_view)} activities logged · A simple personal progress indicator, not an official rating.")

        st.subheader("Emissions by category")
        st.caption("Share of your selected-month footprint by category.")
        render_category_pie(month_view)

        st.subheader("Monthly emissions trend")
        line_col, stacked_col = st.columns(2)
        with line_col:
            st.markdown("#### Daily total")
            render_daily_line(month_view, selected_month)
        with stacked_col:
            st.markdown("#### Daily emissions by category")
            render_stacked_columns(month_view, selected_month)

        st.subheader("Personalized next steps")
        category_totals = month_view.groupby("category", as_index=False)["co2e_kg"].sum().sort_values("co2e_kg", ascending=False)
        positive_totals = category_totals[category_totals["co2e_kg"] > 0].head(3)
        if positive_totals.empty:
            st.info("Your logged activities have no measurable emissions. Keep tracking to see trends over time.")
        else:
            rec_cols = st.columns(min(len(positive_totals), 3))
            for column, (_, row) in zip(rec_cols, positive_totals.iterrows()):
                cat = row["category"]
                column.markdown(
                    f"<div class='insight-card'><strong>{CATEGORY_ICONS.get(cat, '🌱')} {cat}</strong>"
                    f"<span>{row['co2e_kg']:.1f} kg CO₂e this month</span><p>{CATEGORY_TIPS.get(cat, 'Keep tracking to find a practical reduction opportunity.')}</p></div>",
                    unsafe_allow_html=True,
                )

        st.subheader("SDG contribution indicators")
        st.caption("Directional connections to the UN Sustainable Development Goals—not measured or certified SDG impact.")
        render_sdg_cards()

with tab_insights:
    st.subheader("Monthly trend analysis")
    if entries.empty:
        st.info("Log activities to unlock trend analysis, category comparisons, and report exports.")
    else:
        report_month = st.selectbox(
            "Choose a month to analyze", month_options,
            format_func=lambda month: month.strftime("%B %Y"),
            key="report_month",
        )
        report = entries[entries["month"] == report_month].copy()
        report_total = float(report["co2e_kg"].sum())
        report_days = min(date.today().day, report_month.days_in_month) if report_month == pd.Period(date.today(), freq="M") else report_month.days_in_month
        a, b = st.columns(2)
        a.metric("Total emissions", f"{report_total:,.2f} kg CO₂e")
        b.metric("Daily average", f"{report_total / max(report_days, 1):.2f} kg CO₂e")
        st.markdown("#### Category share")
        render_category_pie(report)
        line_col, stacked_col = st.columns(2)
        with line_col:
            st.markdown("#### Daily total")
            render_daily_line(report, report_month)
        with stacked_col:
            st.markdown("#### Daily emissions by category")
            render_stacked_columns(report, report_month)
        st.markdown("#### Category summary")
        summary = report.groupby("category", as_index=False).agg(
            activities=("id", "count"), emissions_kg=("co2e_kg", "sum")
        ).sort_values("emissions_kg", ascending=False)
        st.dataframe(summary, hide_index=True, use_container_width=True)
        st.download_button(
            "⬇️ Export monthly report (CSV)",
            data=report.drop(columns=["month"]).to_csv(index=False).encode("utf-8"),
            file_name=f"eco-ai-carbon-report-{report_month}.csv",
            mime="text/csv",
            type="primary",
        )

with tab_history:
    st.subheader("Activity history")
    if entries.empty:
        st.info("No activities logged yet. Add your first activity with the carbon calculator.")
    else:
        shown = entries.assign(date=entries["date"].dt.date)[
            ["id", "date", "category", "activity", "quantity", "unit", "co2e_kg", "note"]
        ].rename(columns={"co2e_kg": "CO₂e (kg)"})
        st.dataframe(shown, hide_index=True, use_container_width=True)
        with st.expander("Delete an entry"):
            entry_id = st.selectbox("Entry id", shown["id"].tolist())
            if st.button("Delete selected entry", type="primary"):
                db.delete(int(entry_id))
                st.rerun()
