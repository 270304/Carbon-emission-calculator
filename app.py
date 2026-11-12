from datetime import date, timedelta

import pandas as pd
import streamlit as st

import db
from calculator import FACTOR_NOTES, FACTORS, compute

# Approximate India per-capita figure (~1.9 t CO2e/year). Verify before publishing.
INDIA_PER_CAPITA_KG_DAY = 5.3

TIPS = {
    "Transport": "Transport is your biggest source. Replacing a couple of car or two-wheeler "
    "trips a week with metro, bus, or cycling is usually the quickest cut.",
    "Food": "Food leads your footprint. Mutton/beef meals have the highest impact per meal, "
    "so swapping even a few for vegetarian or chicken meals makes a visible difference.",
    "Home energy": "Home energy leads your footprint. Check AC usage and standby loads, "
    "and consider efficient appliances or a rooftop solar option.",
}

st.set_page_config(page_title="Carbon Tracker", page_icon="🌱", layout="centered")
db.init()

st.title("🌱 Daily Carbon Tracker")

with st.sidebar:
    st.header("Your target")
    target = st.number_input(
        "Daily target (kg CO₂e)", min_value=0.5, max_value=50.0,
        value=INDIA_PER_CAPITA_KG_DAY, step=0.5,
    )
    st.caption(f"Default is roughly the India per-capita average (~{INDIA_PER_CAPITA_KG_DAY} kg/day).")
    st.caption(FACTOR_NOTES)

tab_log, tab_dash, tab_hist = st.tabs(["➕ Log", "📊 Dashboard", "🗂 History"])

# ---------- Log ----------
with tab_log:
    category = st.selectbox("Category", list(FACTORS))
    activity = st.selectbox("Activity", list(FACTORS[category]))
    unit, _factor = FACTORS[category][activity]

    with st.form("log_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        when = c1.date_input("Date", date.today(), max_value=date.today())
        qty = c2.number_input(f"Amount ({unit})", min_value=0.0, value=1.0, step=0.5)
        note = st.text_input("Note (optional)")
        submitted = st.form_submit_button("Add entry")

    if submitted:
        if qty <= 0:
            st.warning("Enter an amount greater than zero.")
        else:
            co2e = compute(category, activity, qty)
            db.add_entry(when, category, activity, qty, unit, co2e, note)
            st.success(f"Logged {qty:g} {unit} of {activity}: {co2e:.2f} kg CO₂e")

df = db.load()

# ---------- Dashboard ----------
with tab_dash:
    if df.empty:
        st.info("No entries yet. Log something in the Log tab to see your dashboard.")
    else:
        days = st.radio(
            "Period", [7, 30, 90], format_func=lambda d: f"Last {d} days", horizontal=True
        )
        start = date.today() - timedelta(days=days - 1)
        view = df[df["date"] >= pd.Timestamp(start)]

        if view.empty:
            st.info("No entries in this period.")
        else:
            total = view["co2e_kg"].sum()
            avg = total / days
            m1, m2 = st.columns(2)
            m1.metric("Total", f"{total:.1f} kg CO₂e")
            m2.metric(
                "Daily average", f"{avg:.1f} kg",
                delta=f"{avg - target:+.1f} vs target", delta_color="inverse",
            )

            st.subheader("Daily trend")
            daily = view.groupby("date")["co2e_kg"].sum()
            full_range = pd.date_range(start, date.today())
            st.line_chart(daily.reindex(full_range, fill_value=0))

            st.subheader("By category")
            by_cat = view.groupby("category")["co2e_kg"].sum().sort_values(ascending=False)
            st.bar_chart(by_cat)

            st.info(TIPS.get(by_cat.index[0], ""))

# ---------- History ----------
with tab_hist:
    if df.empty:
        st.info("Nothing logged yet.")
    else:
        shown = df.assign(date=df["date"].dt.date)[
            ["id", "date", "category", "activity", "quantity", "unit", "co2e_kg", "note"]
        ]
        st.dataframe(shown, hide_index=True, width="stretch")

        with st.expander("Delete an entry"):
            entry_id = st.selectbox("Entry id", shown["id"].tolist())
            if st.button("Delete"):
                db.delete(int(entry_id))
                st.rerun()
