"""Eco AI — a personal carbon footprint tracker built with Streamlit."""

import os
from datetime import date

import pandas as pd
import streamlit as st
from groq import Groq

import db
from calculator import FACTOR_NOTES, FACTORS, compute

INDIA_PER_CAPITA_KG_DAY = 5.3
GROQ_MODEL = "llama-3.3-70b-versatile"  # check the Groq console for currently available models
CATEGORY_ICONS = {
    "Transport": "🚲",
    "Food": "🥗",
    "Home energy": "⚡",
    "Waste": "♻️",
}
CATEGORY_COLORS = {
    "Transport": "#2f855a",
    "Food": "#79a96b",
    "Home energy": "#dfad4e",
    "Waste": "#68a7a0",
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
      div[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:18px; padding:1.05rem 1.15rem; box-shadow:0 5px 18px #1b432108; }
      div[data-testid="stMetricLabel"] { color:#64796c; }
      div[data-testid="stMetricValue"] { color:#173b2c; }
      .section-kicker { color:#648071; font-size:.9rem; }
      .insight-card,.sdg-card { background:#fff; border:1px solid var(--line); border-radius:16px; padding:1.15rem; min-height:130px; box-shadow:0 4px 16px #1b432108; }
      .insight-card strong,.sdg-card strong { display:block; color:#173b2c; margin:.35rem 0; }
      .insight-card span,.sdg-card span { color:#718176; font-size:.9rem; }
      .sdg-number { font-weight:800; color:#23845b; font-size:.73rem; letter-spacing:.04em; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button { background:#23845b; border-color:#23845b; border-radius:10px; }
      div.stButton > button:hover, div.stFormSubmitButton > button:hover { background:#176b47; border-color:#176b47; color:white; }
      [data-testid="stTabs"] button { font-weight:600; }
      @media (max-width:640px) { .block-container { padding:1rem 1rem 2rem; } .hero { padding:1.35rem; border-radius:18px; } .hero:after { right:2%; top:3%; } }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Groq AI helpers
# ---------------------------------------------------------------------------
def _get_groq_key() -> str | None:
    """Read the key from Streamlit secrets or the environment (never hard-code it)."""
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets.toml present
        key = None
    return key or os.environ.get("GROQ_API_KEY")


@st.cache_resource(show_spinner=False)
def _groq_client(api_key: str) -> Groq:
    return Groq(api_key=api_key)


def ai_coach_reply(summary: pd.DataFrame, total: float, daily_avg: float, target_kg: float) -> str:
    """Ask Groq for tailored suggestions based on aggregated monthly totals only."""
    key = _get_groq_key()
    if not key:
        return "AI coach is not configured. Add GROQ_API_KEY to .streamlit/secrets.toml or set it as an environment variable."
    breakdown = ", ".join(f"{r.category}: {r.emissions_kg:.1f} kg" for r in summary.itertuples())
    prompt = (
        f"Monthly footprint: {total:.1f} kg CO2e. Daily average: {daily_avg:.2f} kg "
        f"(target {target_kg} kg). By category: {breakdown}. "
        "Give 3 specific, practical ways to reduce this, suited to daily life in India. "
        "Be concise and don't invent numbers."
    )
    try:
        resp = _groq_client(key).chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": "You are a friendly, practical carbon-footprint coach."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=400,
        )
        return resp.choices[0].message.content
    except Exception as exc:
        return f"AI coach is unavailable right now: {exc}"


def ai_chat_reply(history: list[dict], context: str) -> str:
    """Free-form chat about the user's footprint, grounded in a short data summary."""
    key = _get_groq_key()
    if not key:
        return "AI chat is not configured. Add GROQ_API_KEY to .streamlit/secrets.toml or set it as an environment variable."
    system = (
        "You are Eco AI, a friendly carbon-footprint assistant for users in India. "
        "Use only the data summary below for the user's numbers; if something is not in it, say so. "
        "Keep answers short and practical.\n\nData summary:\n" + context
    )
    try:
        resp = _groq_client(key).chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": system}, *history[-10:]],
            temperature=0.4,
            max_tokens=500,
        )
        return resp.choices[0].message.content
    except Exception as exc:
        return f"AI chat is unavailable right now: {exc}"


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
    st.divider()
    if _get_groq_key():
        st.caption("🤖 AI coach: connected")
    else:
        st.caption("🤖 AI coach: add GROQ_API_KEY to enable")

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


def category_chart(data: pd.DataFrame) -> None:
    """Render category emissions in a compact, readable chart."""
    if data.empty or float(data["co2e_kg"].sum()) <= 0:
        st.info("No measurable emissions recorded for this period yet.")
        return
    chart_data = data.groupby("category")["co2e_kg"].sum().sort_values(ascending=True)
    st.bar_chart(chart_data, horizontal=True, color="#39815e", x_label="kg CO₂e", y_label="")


def monthly_trend(data: pd.DataFrame, period: pd.Period) -> None:
    month_dates = pd.date_range(period.start_time.normalize(), period.end_time.normalize(), freq="D")
    daily = data.groupby(data["date"].dt.normalize())["co2e_kg"].sum()
    trend = pd.DataFrame({"Daily emissions (kg CO₂e)": daily.reindex(month_dates, fill_value=0)})
    st.line_chart(trend, use_container_width=True, height=280, color="#39815e")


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
        st.markdown("### Your sustainability snapshot")
        empty_cols = st.columns(4)
        for column, label in zip(empty_cols, ["Monthly footprint", "Daily average", "Sustainability score", "Activities logged"]):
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
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Monthly footprint", f"{total:,.1f} kg", help="Sum of logged emissions in the selected month.")
        k2.metric("Daily average", f"{daily_average:.1f} kg", delta=f"{daily_average - target:+.1f} vs target", delta_color="inverse")
        k3.metric("Sustainability score", f"{score}/100", help="An indicative progress score based on your average versus the daily benchmark.")
        k4.metric("Activities logged", f"{len(month_view)}")
        st.caption(f"Score status: **{score_label}** · A simple personal progress indicator, not an official rating.")

        left_chart, right_chart = st.columns([1, 1.35])
        with left_chart:
            st.subheader("Emissions by category")
            category_chart(month_view)
        with right_chart:
            st.subheader("Monthly trend")
            monthly_trend(month_view, selected_month)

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
        report_daily_avg = report_total / max(report_days, 1)
        a, b = st.columns(2)
        a.metric("Total emissions", f"{report_total:,.2f} kg CO₂e")
        b.metric("Daily average", f"{report_daily_avg:.2f} kg CO₂e")
        col_chart, col_trend = st.columns([1, 1.4])
        with col_chart:
            st.markdown("#### Category comparison")
            category_chart(report)
        with col_trend:
            st.markdown("#### Day-by-day emissions")
            monthly_trend(report, report_month)
        st.markdown("#### Category summary")
        summary = report.groupby("category", as_index=False).agg(
            activities=("id", "count"), emissions_kg=("co2e_kg", "sum")
        ).sort_values("emissions_kg", ascending=False)
        st.dataframe(summary, hide_index=True, use_container_width=True)

        # ---- AI coach (Groq) -------------------------------------------------
        st.markdown("#### 🤖 AI coach")
        st.caption("Sends only your monthly category totals (no notes) to Groq to generate suggestions.")
        coach_key = f"coach_{report_month}"
        if st.button("Get personalized suggestions", key="coach_btn"):
            with st.spinner("Thinking..."):
                st.session_state[coach_key] = ai_coach_reply(summary, report_total, report_daily_avg, target)
        if coach_key in st.session_state:
            st.info(st.session_state[coach_key])

        # ---- Chat about your footprint --------------------------------------
        with st.expander("💬 Chat with Eco AI about your footprint"):
            context = (
                f"Month: {report_month.strftime('%B %Y')}. Total: {report_total:.1f} kg CO2e. "
                f"Daily average: {report_daily_avg:.2f} kg (target {target} kg). "
                + ", ".join(f"{r.category}: {r.emissions_kg:.1f} kg" for r in summary.itertuples())
            )
            if "chat_history" not in st.session_state:
                st.session_state.chat_history = []
            for msg in st.session_state.chat_history:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
            question = st.chat_input("Ask how to cut your footprint…")
            if question:
                st.session_state.chat_history.append({"role": "user", "content": question})
                with st.spinner("Thinking..."):
                    answer = ai_chat_reply(st.session_state.chat_history, context)
                st.session_state.chat_history.append({"role": "assistant", "content": answer})
                st.rerun()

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
