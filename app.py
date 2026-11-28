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
CATEGORY_TIPS = {
    "Transport": "Try replacing a few solo car or two-wheeler trips with public transit, carpooling, cycling, or walking.",
    "Food": "Plan meals to avoid food waste, and try swapping a few high-impact meat meals for plant-forward options.",
    "Home energy": "Reduce AC use where practical, switch off standby loads, and choose efficient appliances or renewable electricity.",
    "Waste": "Separate recyclables and compost food scraps. Buying only what you need is often the easiest waste reduction.",
}

st.set_page_config(page_title="Eco AI | Carbon tracker", page_icon="🌿", layout="wide")
db.init()

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
      :root { --eco-ink:#173b2c; --eco-green:#23845b; --eco-mint:#eaf5ee; --eco-muted:#6d8175; }
      .stApp { background: linear-gradient(180deg,#f6faf6 0%,#f8faf8 45%,#f4f8f4 100%); color:var(--eco-ink); }
      h1,h2,h3,[data-testid="stMetricValue"] { font-family:'Manrope',sans-serif; }
      .block-container { max-width:1200px; padding-top:2rem; padding-bottom:3rem; }
      .hero { padding:1.55rem 1.8rem; border:1px solid #dcebe0; border-radius:22px; background:linear-gradient(115deg,#e7f4e9,#f4f9ef 62%,#e6f2e7); margin-bottom:1.2rem; }
      .eyebrow { color:#39815e; text-transform:uppercase; font-weight:800; letter-spacing:.12em; font-size:.72rem; }
      .hero h1 { font-size:clamp(1.8rem,4vw,2.7rem); margin:.35rem 0 .4rem; color:#173b2c; }
      .hero p { color:#62786a; margin:0; font-size:1rem; }
      div[data-testid="stMetric"] { background:#fff; border:1px solid #e3ece5; border-radius:16px; padding:1rem 1.1rem; box-shadow:0 3px 14px #1b43210a; }
      div[data-testid="stMetricLabel"] { color:#64796c; }
      .sdg-card { background:#fff; border:1px solid #e3ece5; border-radius:15px; padding:1rem; min-height:122px; }
      .sdg-number { font-weight:800; color:#23845b; font-size:.75rem; letter-spacing:.04em; }
      .sdg-card strong { display:block; color:#173b2c; margin:.35rem 0; }
      .sdg-card span { color:#718176; font-size:.86rem; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button { background:#23845b; border-color:#23845b; border-radius:10px; }
      @media (max-width:640px) { .block-container { padding:1rem 1rem 2rem; } .hero { padding:1.2rem; border-radius:16px; } }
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
    "<p>Understand your footprint across everyday choices and find a practical next step.</p></div>",
    unsafe_allow_html=True,
)

tab_dashboard, tab_log, tab_history = st.tabs(["📊  Dashboard", "➕  Add activity", "🗂  Activity history"])

with tab_log:
    st.subheader("Log an activity")
    st.caption("Add travel, energy use, meals, or waste. Your estimate is saved to this device's local database.")
    with st.form("log_form", clear_on_submit=True):
        category = st.selectbox("What would you like to track?", list(FACTORS), format_func=lambda item: f"{CATEGORY_ICONS.get(item, '🌱')}  {item}")
        activity = st.selectbox("Activity", list(FACTORS[category]))
        unit, _factor = FACTORS[category][activity]
        left, right = st.columns(2)
        when = left.date_input("Activity date", value=date.today(), max_value=date.today())
        quantity = right.number_input(f"Amount ({unit})", min_value=0.0, value=1.0, step=0.5)
        note = st.text_input("Note (optional)", placeholder="e.g. commute, weekly groceries")
        submitted = st.form_submit_button("Add to my footprint", type="primary", use_container_width=True)
    if submitted:
        if quantity <= 0:
            st.warning("Enter an amount greater than zero.")
        else:
            emissions = compute(category, activity, quantity)
            db.add_entry(when, category, activity, quantity, unit, emissions, note)
            st.success(f"Added {emissions:.2f} kg CO₂e from {activity}.")

entries = db.load()

with tab_dashboard:
    if entries.empty:
        st.info("Your dashboard is ready when you are. Add an activity to see your footprint, trends, and recommendations.")
        st.markdown("**Track across four everyday areas:** transportation · electricity & home energy · food · waste")
    else:
        entries = entries.copy()
        entries["month"] = entries["date"].dt.to_period("M")
        month_options = sorted(entries["month"].unique(), reverse=True)
        selected_month = st.selectbox(
            "Reporting month", month_options,
            format_func=lambda month: month.strftime("%B %Y"),
        )
        month_view = entries[entries["month"] == selected_month].copy()
        month_start = selected_month.start_time.normalize()
        month_end = selected_month.end_time.normalize()
        elapsed_days = min(date.today().day, selected_month.days_in_month) if selected_month == pd.Period(date.today(), freq="M") else selected_month.days_in_month
        total = float(month_view["co2e_kg"].sum())
        daily_average = total / max(elapsed_days, 1)
        score = max(0, min(100, round(100 * (1 - daily_average / (2 * target)))))
        score_label = "On track" if daily_average <= target else "Room to improve"

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Monthly footprint", f"{total:,.1f} kg", help="Sum of logged emissions in the selected month.")
        k2.metric("Daily average", f"{daily_average:.1f} kg", delta=f"{daily_average - target:+.1f} vs target", delta_color="inverse")
        k3.metric("Sustainability score", f"{score}/100", help="An indicative score based on your average versus the daily benchmark.")
        k4.metric("Activities logged", f"{len(month_view)}", help="Entries recorded in the selected month.")
        st.caption(f"Score status: **{score_label}** · The score is a simple personal progress indicator, not an official rating.")

        left_chart, right_chart = st.columns([1, 1.35])
        with left_chart:
            st.subheader("Emissions by category")
            category_totals = month_view.groupby("category", as_index=False)["co2e_kg"].sum().sort_values("co2e_kg", ascending=False)
            if category_totals["co2e_kg"].sum() > 0:
                pie_spec = {
                    "mark": {"type": "arc", "innerRadius": 62, "stroke": "#ffffff", "strokeWidth": 3},
                    "encoding": {
                        "theta": {"field": "co2e_kg", "type": "quantitative"},
                        "color": {"field": "category", "type": "nominal", "scale": {"range": ["#2e8b62", "#8abf72", "#e4b85c", "#6aa8a0"]}, "legend": {"orient": "bottom"}},
                        "tooltip": [{"field": "category", "type": "nominal"}, {"field": "co2e_kg", "type": "quantitative", "title": "kg CO₂e", "format": ".2f"}],
                    },
                    "view": {"stroke": None},
                }
                st.vega_lite_chart(category_totals, pie_spec, use_container_width=True)
            else:
                st.info("No measurable emissions recorded for this month yet.")
        with right_chart:
            st.subheader("Monthly trend")
            month_dates = pd.date_range(month_start, month_end, freq="D")
            daily = month_view.groupby(month_view["date"].dt.normalize())["co2e_kg"].sum()
            trend = pd.DataFrame({"Daily emissions (kg CO₂e)": daily.reindex(month_dates, fill_value=0)})
            st.line_chart(trend, use_container_width=True)

        st.subheader("Your biggest opportunities")
        top_categories = category_totals.sort_values("co2e_kg", ascending=False)
        if not top_categories.empty:
            rec_cols = st.columns(min(len(top_categories), 3))
            for index, (_, row) in enumerate(top_categories.head(3).iterrows()):
                with rec_cols[index]:
                    cat = row["category"]
                    st.markdown(f"**{CATEGORY_ICONS.get(cat, '🌱')} {cat}** · {row['co2e_kg']:.1f} kg CO₂e")
                    st.write(CATEGORY_TIPS.get(cat, "Keep tracking to discover a practical reduction opportunity."))

        st.subheader("Your contribution to the SDGs")
        st.caption("These are directional connections to the UN Sustainable Development Goals, not measured or certified SDG impact.")
        sdg1, sdg2, sdg3 = st.columns(3)
        sdg1.markdown("<div class='sdg-card'><div class='sdg-number'>SDG 13 · CLIMATE ACTION</div><strong>Measure and reduce emissions</strong><span>Tracking your footprint helps make climate-conscious choices visible.</span></div>", unsafe_allow_html=True)
        sdg2.markdown("<div class='sdg-card'><div class='sdg-number'>SDG 12 · RESPONSIBLE CONSUMPTION</div><strong>Make resources count</strong><span>Food and waste tracking can support less wasteful daily habits.</span></div>", unsafe_allow_html=True)
        sdg3.markdown("<div class='sdg-card'><div class='sdg-number'>SDG 11 · SUSTAINABLE CITIES</div><strong>Choose lower-carbon mobility</strong><span>Logging public transit, walking, and cycling highlights urban travel options.</span></div>", unsafe_allow_html=True)

        st.download_button(
            "⬇️ Export monthly report (CSV)",
            data=month_view.drop(columns=["month"]).to_csv(index=False).encode("utf-8"),
            file_name=f"eco-ai-carbon-report-{selected_month}.csv",
            mime="text/csv",
        )

with tab_history:
    if entries.empty:
        st.info("No activities logged yet.")
    else:
        shown = entries.assign(date=entries["date"].dt.date)[["id", "date", "category", "activity", "quantity", "unit", "co2e_kg", "note"]]
        st.dataframe(shown, hide_index=True, use_container_width=True)
        with st.expander("Delete an entry"):
            entry_id = st.selectbox("Entry id", shown["id"].tolist())
            if st.button("Delete selected entry"):
                db.delete(int(entry_id))
                st.rerun()
