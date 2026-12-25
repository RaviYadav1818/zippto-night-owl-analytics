import json
import sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        div[data-testid="stPlotlyChart"] {
            border: 1.5px solid #CBD5E1;
            border-radius: 12px;
            padding: 10px 12px 6px 12px;
            background-color: #FFFFFF;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
            margin-bottom: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

COLOR_NIGHT = "#0D9488"
COLOR_DAY = "#1E293B"
COLOR_PROFIT = "#16A34A"
COLOR_LOSS = "#DC2626"
COLOR_WARN = "#F59E0B"
COLOR_TOTAL = "#0F172A"

def style_chart(fig, title=None, x_title=None, y_title=None, height=400, show_legend=True):
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#0F172A", family="Arial, sans-serif"), x=0.02, xanchor="left") if title else None,
        height=height,
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(color="#1E293B", size=12, family="Arial, sans-serif"),
        margin=dict(l=52, r=28, t=58, b=52),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            title_text="",
            font=dict(size=12, color="#1E293B"),
        ),
        hoverlabel=dict(bgcolor="#0F172A", font_color="#FFFFFF", font_size=12),
    )
    fig.update_xaxes(
        title_text=x_title,
        showline=True,
        linecolor="#94A3B8",
        linewidth=1,
        showgrid=False,
        tickfont=dict(size=11, color="#334155"),
        title_font=dict(size=12, color="#0F172A"),
    )
    fig.update_yaxes(
        title_text=y_title,
        showline=True,
        linecolor="#94A3B8",
        linewidth=1,
        showgrid=True,
        gridcolor="#E2E8F0",
        gridwidth=1,
        zeroline=True,
        zerolinecolor="#64748B",
        zerolinewidth=1.2,
        tickfont=dict(size=11, color="#334155"),
        title_font=dict(size=12, color="#0F172A"),
    )
    return fig

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
TBL_DIR = ROOT / "reports" / "tables"
DB_PATH = ROOT / "data" / "zippto.db"

with open(ROOT / "cost_sheet.json") as f:
    COST_SHEET = json.load(f)

GM_RATE = COST_SHEET["gross_margin_on_goods"]

@st.cache_data
def load_data():
    df = pd.read_parquet(CLEAN_DIR / "clean_delivered.parquet")
    sn = pd.read_parquet(CLEAN_DIR / "store_nights.parquet")
    exp = pd.read_csv(ROOT / "experiment_assignment.csv")
    df["gross_margin_goods"] = GM_RATE * (df["gmv"] - df["discount"])
    df["net_revenue"] = df["gross_margin_goods"] + df["delivery_fee"]
    df["var_cm"] = df["net_revenue"] - df["rider_cost_per_order"] - df["packaging_cost"]

    def h_band(h):
        if h == 0: return "00:00–01:00"
        if h == 1: return "01:00–02:00"
        if h == 2: return "02:00–03:00"
        if h == 3: return "03:00–04:00"
        if h < 6: return "04:00–06:00"
        if h < 12: return "06:00–12:00"
        if h < 18: return "12:00–18:00"
        if h < 22: return "18:00–22:00"
        return "22:00–24:00"

    df["hour_band"] = df["order_hour_ist"].map(h_band)
    return df, sn, exp

@st.cache_resource
def get_sqlite_conn():
    if DB_PATH.exists():
        return sqlite3.connect(DB_PATH, check_same_thread=False)
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    d = pd.read_parquet(CLEAN_DIR / "clean_delivered.parquet").copy()
    for col in ["created_at_ist", "refunded_at_ist"]:
        if col in d.columns:
            d[col] = d[col].astype(str)
    for col in ["since_launch", "is_night", "is_refunded", "on_time", "was_utc", "night_enabled"]:
        if col in d.columns:
            d[col] = d[col].astype(int)
    d.to_sql("delivered_orders", conn, index=False)
    pd.read_parquet(CLEAN_DIR / "store_nights.parquet").to_sql("store_nights", conn, index=False)
    pd.read_csv(ROOT / "experiment_assignment.csv").to_sql("experiment_assignment", conn, index=False)
    return conn

@st.cache_data
def load_tables():
    out = {}
    for name in [
        "ue_night_vs_day", "ue_by_hour_band", "ue_by_city_time_band",
        "ue_by_store_night", "exp_treatment_effects", "exp_weekly_novelty",
        "exp_by_city", "bonus_halo_tiers", "bonus_forecast_daily",
        "bonus_forecast_by_city", "bonus_forecast_backtest",
    ]:
        p = TBL_DIR / f"{name}.csv"
        if p.exists():
            out[name] = pd.read_csv(p)
    audit_path = CLEAN_DIR / "m1_audit_log.csv"
    if audit_path.exists():
        out["audit"] = pd.read_csv(audit_path)
    return out

df_all, sn_all, exp_all = load_data()
tables = load_tables()

if "page" not in st.session_state:
    st.session_state["page"] = "Home"

st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("10-min grocery · Midnight–4 AM analysis")

if st.sidebar.button(
    "🏠 Home",
    type="primary" if st.session_state["page"] == "Home" else "secondary",
    width="stretch",
):
    st.session_state["page"] = "Home"
    st.rerun()

if st.sidebar.button(
    "📊 Dashboard",
    type="primary" if st.session_state["page"] == "Dashboard" else "secondary",
    width="stretch",
):
    st.session_state["page"] = "Dashboard"
    st.rerun()

st.sidebar.divider()

if st.session_state["page"] == "Home":
    st.title("Zippto Night Owl — Late-Night Delivery Analytics")
    st.caption("10-Minute Grocery Profitability & Free-Delivery Experiment · 16 Weeks (3 Aug – 22 Nov 2026) · 4 Cities")

    st.markdown(
        """
        ### About This Project
        **Zippto** is a 10-minute grocery delivery app across **Bengaluru, Mumbai, Gurugram, and Hyderabad**.
        On **28 September 2026 (00:00 IST)**, Zippto launched **Night Owl** (`00:00–04:00 IST` delivery) and
        waived the ₹25 delivery fee for a random half of customers.

        - **CFO thinks:** Late-night orders burn cash.
        - **Growth thinks:** Late-night orders build a habit.
        - **Objective:** Clean 340,249 raw order rows, compute true unit economics (including fixed store-night costs),
          evaluate the free-delivery A/B experiment, and deliver a clear data-backed decision.
        """
    )

    st.success(
        "**Conclusion:** Both sides are half right. Night orders earn **+₹48.71/order** in variable margin, "
        "but fixed night store costs (`₹2,300/store-night` = `₹70.23/order`) turn overall margin negative at "
        "**−₹21.52/order (−₹6.32L over 8 weeks)**. **Gurugram & Hyderabad** drive **83.8%** of total losses. "
        "Free delivery is a **novelty trap** — its **+36.6%** Week 1 lift decays to **−0.03% by Week 8 (p = 0.994)** "
        "while destroying **−₹12.48/assigned user** in variable margin."
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Raw Rows Audited", "340,249")
    m2.metric("Clean Delivered Orders", "316,981")
    m3.metric("Night CM / Order", "−₹21.52")
    m4.metric("Gurugram + Hyd Loss Share", "83.8%")

    st.subheader("1. Dataset Used")
    st.dataframe(
        pd.DataFrame([
            {"File": "orders.csv", "Rows": "340,249", "Details": "16 weeks of raw orders with promos, refunds (-R negative rows), mixed UTC/IST timestamps, duplicates & test rows"},
            {"File": "customers.csv", "Rows": "42,000", "Details": "Customer master table with city and signup date"},
            {"File": "stores.csv", "Rows": "28", "Details": "7 stores per city; 4 night-enabled per city (16 total)"},
            {"File": "riders.csv", "Rows": "240", "Details": "60 riders per city"},
            {"File": "experiment_assignment.csv", "Rows": "42,000", "Details": "Random 50/50 split: free_delivery (21,098) vs control (20,902)"},
            {"File": "cost_rider_by_hour.csv", "Rows": "24", "Details": "Rider cost/order by hour (₹58 night, ₹42 late/early, ₹34 day)"},
            {"File": "cost_sheet.json", "Rows": "1 config", "Details": "22% gross margin on (GMV − discount), ₹7 packaging, ₹2,300/store-night"},
        ]),
        width="stretch",
        hide_index=True,
    )

    st.subheader("2. How the Project Was Done (Step-by-Step)")
    st.dataframe(
        pd.DataFrame([
            {"Step": "1. Raw Profiling", "Script": "scripts/01_profile_raw.py", "What Was Done": "Checked schemas, nulls, duplicate IDs, timestamp formats, negative values & joins"},
            {"Step": "2. Data Cleaning (M1)", "Script": "scripts/02_clean_and_audit.py", "What Was Done": "Converted 102,224 UTC rows to IST, standardized 13 city spellings to 4, removed 3,702 duplicates & 900 test rows, reconciled 10,005 refunds, built 896 store-night spine"},
            {"Step": "3. 12 SQL Questions (M3)", "Script": "scripts/03_q12_sql.py · sql/q1_to_q12.sql", "What Was Done": "Answered Q1–Q12 with executable SQLite/DuckDB SQL and cross-checked in pandas"},
            {"Step": "4. Unit Economics (M2)", "Script": "scripts/04_unit_economics.py", "What Was Done": "Built contribution margin waterfall by time band, hour band, city, store & week"},
            {"Step": "5. A/B Experiment (M4)", "Script": "scripts/05_experiment.py", "What Was Done": "SRM check, pre-launch balance, compliance check, ITT Welch t-tests, 95% CIs & Week 1–8 novelty test"},
            {"Step": "6. Bonus Analyses", "Script": "scripts/06_bonus_analysis.py", "What Was Done": "Tested daytime order halo (naive, DiD, causal A/B) and 4-week night demand forecast"},
            {"Step": "7. Charts & Dashboard (M5)", "Script": "scripts/07_generate_charts.py · dashboard/app.py", "What Was Done": "Generated 5 PNG report charts and built this interactive Streamlit dashboard + SQL chat"},
        ]),
        width="stretch",
        hide_index=True,
    )

    if "audit" in tables:
        with st.expander("View M1 Data Quality Audit Log (Before → After Counts)"):
            st.dataframe(tables["audit"], width="stretch", hide_index=True)

    col_tools, col_formula = st.columns(2)
    with col_tools:
        st.subheader("3. Tools & Tech Stack Used")
        st.markdown(
            """
            - **Python 3.12** — Core scripting & analytics
            - **Pandas & NumPy** — Data cleaning, transformation, KPI aggregations
            - **SQL (SQLite / DuckDB)** — Q1–Q12 business queries & *Ask the Data* chat
            - **SciPy** — SRM chi-square test, Welch t-tests, 95% CIs, trend tests
            - **Scikit-learn** — 4-week demand forecasting & holdout backtesting
            - **Plotly & Matplotlib** — Interactive visuals & report charts
            - **Streamlit & PyArrow (Parquet)** — Interactive dashboard & compact data layer
            """
        )
    with col_formula:
        st.subheader("4. Unit Economics Formula")
        st.code(
            "Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee\n"
            "Variable CM = Net Revenue − Rider Cost − Packaging (₹7)\n"
            "Total CM    = Variable CM − Fixed Night Store Cost\n\n"
            "Fixed Cost  = ₹2,300 × 16 stores × 56 nights = ₹20,60,800\n"
            "Night Hours = 00:00–04:00 IST  |  Rider = ₹58/order\n"
            "Launch Date = 28 Sep 2026 00:00 IST (Weeks 9–16)",
            language="text",
        )

    st.subheader("5. Q1–Q12 Summary Answers")
    st.dataframe(
        pd.DataFrame([
            {"#": "Q1", "Question": "Delivered orders after cleaning (16 weeks)", "Answer": "316,981"},
            {"#": "Q2", "Question": "Net GMV by city since launch (ranked)", "Answer": "#1 Bengaluru ₹32.12M · #2 Mumbai ₹29.16M · #3 Gurugram ₹17.02M · #4 Hyderabad ₹16.82M"},
            {"#": "Q3", "Question": "Night share of orders since launch", "Answer": "16.89% (29,343 / 173,726)"},
            {"#": "Q4", "Question": "AOV (gross GMV) — night vs day", "Answer": "Night ₹475.08 · Day ₹575.30"},
            {"#": "Q5", "Question": "On-time % — night vs day", "Answer": "Night 80.31% · Day 66.58%"},
            {"#": "Q6", "Question": "Contribution margin/order — night vs day", "Answer": "Night −₹21.52 (−₹6.32L) · Day +₹97.17 (+₹1.40Cr)"},
            {"#": "Q7", "Question": "Most negative city (CM / night order)", "Answer": "Hyderabad (−₹52.14/order)"},
            {"#": "Q8", "Question": "Night repeat rate (≥2 orders)", "Answer": "85.72% (7,687 / 8,968 customers)"},
            {"#": "Q9", "Question": "Refund rate (% of GMV) — night vs day", "Answer": "Night 2.72% · Day 1.81%"},
            {"#": "Q10", "Question": "Duplicate order rows removed", "Answer": "3,702 (3,685 excl. test rows first)"},
            {"#": "Q11", "Question": "Raw rows with UTC timestamps", "Answer": "102,224 (legacy_pos, trailing Z)"},
            {"#": "Q12", "Question": "Experiment orders/user & % lift", "Answer": "0.7467 vs 0.6501 (+14.86%; decays to −0.03% by Wk 8)"},
        ]),
        width="stretch",
        hide_index=True,
    )

    st.subheader("6. Recommended Actions")
    r1, r2, r3 = st.columns(3)
    with r1:
        st.warning("**1. End Free Delivery**\n\nRestore ₹25 night fee immediately. Saves **₹5.24L / 8 wks** vs. full rollout while keeping control-level **83.3%** repeat rate.")
    with r2:
        st.error("**2. Consolidate Weak Cities**\n\nPause or halve night stores in **Gurugram** & **Hyderabad** (4 → 1–2 stores) to eliminate up to **₹5.29L** (83.8% of night losses).")
    with r3:
        st.success("**3. Focus Core Cities & Hours**\n\nKeep **Bengaluru & Mumbai** (`SBEN01` is already profitable at **+₹0.25/ord**). Test closing **`02:00–04:00 IST`**.")

    st.info("Click **📊 Dashboard** on the left sidebar to explore interactive filters, KPIs, unit economics waterfall, A/B experiment charts, demand forecast, and the live SQL chat.")

else:
    period_opt = st.sidebar.radio(
        "Period",
        ["Since Launch (Weeks 9–16)", "All 16 Weeks", "Pre-Launch (Weeks 1–8)"],
        index=0,
    )

    all_cities = sorted(df_all["city_clean"].unique())
    sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

    hb_order = [
        "00:00–01:00", "01:00–02:00", "02:00–03:00", "03:00–04:00",
        "06:00–12:00", "12:00–18:00", "18:00–22:00", "22:00–24:00",
    ]
    time_quick = st.sidebar.radio("Time Band Preset", ["All Hours", "Night (00–04)", "Day (04–24)", "Custom"], index=0)
    if time_quick == "Night (00–04)":
        sel_hb = hb_order[:4]
    elif time_quick == "Day (04–24)":
        sel_hb = hb_order[4:]
    elif time_quick == "All Hours":
        sel_hb = hb_order
    else:
        sel_hb = st.sidebar.multiselect("Hour Band", hb_order, default=hb_order)

    if period_opt == "Since Launch (Weeks 9–16)":
        wk_min, wk_max = 9, 16
    elif period_opt == "Pre-Launch (Weeks 1–8)":
        wk_min, wk_max = 1, 8
    else:
        wk_min, wk_max = 1, 16
    sel_weeks = st.sidebar.slider("Week Range", wk_min, wk_max, (wk_min, wk_max))

    sel_groups = st.sidebar.multiselect(
        "Experiment Group",
        ["free_delivery", "control"],
        default=["free_delivery", "control"],
    )

    mask = (
        df_all["city_clean"].isin(sel_cities)
        & df_all["hour_band"].isin(sel_hb)
        & df_all["week_num"].between(sel_weeks[0], sel_weeks[1])
        & df_all["experiment_group"].isin(sel_groups)
    )
    f = df_all[mask].copy()

    night_dates_sel = sorted(df_all.loc[df_all["week_num"].between(sel_weeks[0], sel_weeks[1]) & df_all["since_launch"], "order_date_ist"].unique())
    night_hb_sel = [h for h in sel_hb if h in hb_order[:4]]
    if len(night_dates_sel) > 0 and len(night_hb_sel) > 0:
        sn_sel = sn_all[sn_all["city"].isin(sel_cities) & sn_all["order_date_ist"].isin(night_dates_sel)]
        hr_frac = len(night_hb_sel) / 4.0
        grp_frac = len(sel_groups) / 2.0
        fixed_cost_applied = float(sn_sel["night_store_cost"].sum()) * hr_frac * grp_frac
        fixed_note = (
            f"Includes ₹{fixed_cost_applied:,.0f} fixed night store cost "
            f"({len(sn_sel)} store-nights × ₹2,300 × {hr_frac:.0%} night hrs"
            + (" × 50% arm alloc)" if grp_frac < 1 else ")")
        )
    else:
        fixed_cost_applied = 0.0
        fixed_note = "No night store fixed cost applied for current selection."

    st.title("Zippto Night Owl — Executive Dashboard")
    st.caption(
        "Settle the debate: **CFO (nights burn cash)** vs **Growth (nights build a habit)** · "
        "All timestamps standardized to IST · Cleaned delivered orders only."
    )

    if len(f) == 0:
        st.warning("No orders match the current filter selection.")
        st.stop()

    n_orders = len(f)
    gross_gmv = f["gmv"].sum()
    net_gmv = f["net_gmv"].sum()
    aov = f["gmv"].mean()
    var_cm_tot = f["var_cm"].sum()
    tot_cm = var_cm_tot - fixed_cost_applied
    cm_per_ord = tot_cm / n_orders
    cust_counts = f.groupby("customer_id")["order_id"].count()
    repeat_rate = (cust_counts >= 2).mean() * 100
    on_time_pct = f["on_time"].mean() * 100
    refund_rate = f["refund_amount"].sum() / gross_gmv * 100

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Delivered Orders", f"{n_orders:,}")
    c2.metric("Net GMV", f"₹{net_gmv/1e6:.2f}M", f"Gross ₹{gross_gmv/1e6:.2f}M", delta_color="off")
    c3.metric("AOV (Gross GMV)", f"₹{aov:.2f}", f"Refund {refund_rate:.2f}%", delta_color="off")
    c4.metric("Margin / Order", f"₹{cm_per_ord:.2f}", f"Var CM ₹{var_cm_tot/n_orders:.2f}", delta_color="normal" if cm_per_ord >= 0 else "inverse")
    c5.metric("Repeat Rate (≥2)", f"{repeat_rate:.1f}%", f"{len(cust_counts):,} customers", delta_color="off")
    c6.metric("On-Time %", f"{on_time_pct:.1f}%", f"Avg {f['delivered_minutes'].mean():.1f} min", delta_color="off")
    st.caption(f"ℹ️ {fixed_note}")

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview & Drill-Down",
        "💰 Unit Economics",
        "🧪 A/B Experiment",
        "🔮 Halo & Forecast (Bonus)",
        "💬 Ask the Data (Bonus)",
    ])

    with tab1:
        col_a, col_b = st.columns(2)
        with col_a:
            wk_agg = f.groupby(["week_num", "time_band"], as_index=False).agg(orders=("order_id", "count"))
            fig_wk = px.bar(
                wk_agg, x="week_num", y="orders", color="time_band",
                color_discrete_map={"Night (00-04)": COLOR_NIGHT, "Day (04-24)": COLOR_DAY},
                text_auto=True,
            )
            fig_wk.update_traces(marker_line_color="#FFFFFF", marker_line_width=0.6, textposition="inside", textfont_size=10)
            style_chart(fig_wk, title="Delivered Orders by Week & Time Band", x_title="Week Number", y_title="Delivered Orders")
            st.plotly_chart(fig_wk, width="stretch")

        with col_b:
            city_agg = f.groupby(["city_clean", "time_band"], as_index=False).agg(net_gmv=("net_gmv", "sum"))
            city_agg["net_gmv_m"] = city_agg["net_gmv"] / 1e6
            fig_city = px.bar(
                city_agg, x="city_clean", y="net_gmv_m", color="time_band", barmode="group",
                color_discrete_map={"Night (00-04)": COLOR_NIGHT, "Day (04-24)": COLOR_DAY},
                text=city_agg["net_gmv_m"].map(lambda v: f"₹{v:.1f}M"),
            )
            fig_city.update_traces(marker_line_color="#FFFFFF", marker_line_width=0.8, textposition="outside", textfont_size=11)
            style_chart(fig_city, title="Net GMV by City & Time Band", x_title="City", y_title="Net GMV (₹ Millions)")
            fig_city.update_yaxes(tickprefix="₹", ticksuffix="M")
            st.plotly_chart(fig_city, width="stretch")

        st.subheader("🔍 Drill-Down: City → Store")
        drill_city = st.selectbox("Select city to drill into stores", ["All Cities"] + sel_cities)
        d_df = f if drill_city == "All Cities" else f[f["city_clean"] == drill_city]
        store_tbl = d_df.groupby(["city_clean", "store_id", "night_enabled"], as_index=False).agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            aov=("gmv", "mean"),
            on_time_pct=("on_time", lambda s: s.mean() * 100),
            var_cm_per_ord=("var_cm", "mean"),
        )
        ref_s = d_df.groupby("store_id", as_index=False).agg(g=("gmv", "sum"), r=("refund_amount", "sum"))
        store_tbl = store_tbl.merge(ref_s, on="store_id")
        store_tbl["refund_rate_pct"] = (store_tbl["r"] / store_tbl["g"]) * 100
        store_tbl = store_tbl.drop(columns=["g", "r"]).sort_values("orders", ascending=False)
        st.dataframe(store_tbl.round(2), width="stretch", hide_index=True)

    with tab2:
        st.subheader("Night Contribution Margin Waterfall (Since Launch, Per Order)")
        nd = tables["ue_night_vs_day"]
        nr = nd[nd["time_band"].str.startswith("Night")].iloc[0]
        wf_fig = go.Figure(go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "total", "relative", "relative", "total", "relative", "total"],
            x=["Gross GMV<br>(22%)", "Discount<br>(22%)", "Delivery<br>Fee", "Net<br>Revenue", "Rider<br>Cost", "Packaging", "Variable<br>CM", "Night Store<br>Fixed", "Total CM<br>/ Order"],
            y=[
                round(0.22 * nr["avg_gmv"], 2),
                round(-0.22 * nr["avg_discount"], 2),
                nr["avg_delivery_fee"],
                0,
                -nr["avg_rider_cost"],
                -nr["avg_packaging"],
                0,
                -nr["avg_fixed_store_cost"],
                0,
            ],
            text=[
                f"₹{0.22 * nr['avg_gmv']:.1f}",
                f"−₹{0.22 * nr['avg_discount']:.1f}",
                f"+₹{nr['avg_delivery_fee']:.1f}",
                f"₹{nr['avg_net_revenue']:.1f}",
                f"−₹{nr['avg_rider_cost']:.1f}",
                f"−₹{nr['avg_packaging']:.1f}",
                f"₹{nr['avg_var_cm']:.1f}",
                f"−₹{nr['avg_fixed_store_cost']:.1f}",
                f"₹{nr['avg_total_cm']:.1f}",
            ],
            connector={"line": {"color": "#94A3B8", "width": 1.2, "dash": "dot"}},
            decreasing={"marker": {"color": COLOR_LOSS}},
            increasing={"marker": {"color": COLOR_PROFIT}},
            totals={"marker": {"color": COLOR_TOTAL}},
            textposition="outside",
            textfont=dict(size=11, color="#0F172A"),
        ))
        style_chart(wf_fig, title="Night Order Contribution Margin Waterfall (00:00–04:00 IST)", y_title="INR per Delivered Order (₹)", height=440, show_legend=False)
        wf_fig.update_yaxes(tickprefix="₹", range=[-42, 138])
        st.plotly_chart(wf_fig, width="stretch")

        c_l, c_r = st.columns(2)
        with c_l:
            ctb = tables["ue_by_city_time_band"]
            cn = ctb[ctb["time_band"].str.startswith("Night")].sort_values("cm_per_ord").copy()
            cn["severity"] = cn["cm_per_ord"].apply(lambda v: "High Loss (< −₹20)" if v < -20 else "Near Break-Even")
            fig_cm = px.bar(
                cn, x="city", y="cm_per_ord", color="severity",
                color_discrete_map={"High Loss (< −₹20)": COLOR_LOSS, "Near Break-Even": COLOR_WARN},
                text=cn["cm_per_ord"].map(lambda v: f"₹{v:.2f}"),
            )
            fig_cm.update_traces(marker_line_color="#FFFFFF", marker_line_width=0.8, textposition="outside", textfont_size=11)
            fig_cm.add_hline(y=0, line_dash="dash", line_color="#0F172A", line_width=1.4)
            style_chart(fig_cm, title="Night Margin per Order by City (Fully Loaded)", x_title="City", y_title="CM per Order (₹)")
            fig_cm.update_yaxes(tickprefix="₹", range=[-66, 12])
            st.plotly_chart(fig_cm, width="stretch")

        with c_r:
            hb_tbl = tables["ue_by_hour_band"].copy()
            hb_tbl["status"] = hb_tbl["cm_per_ord_equal_hr"].apply(lambda v: "Profitable" if v > 0 else "Loss-Making")
            fig_hb = px.bar(
                hb_tbl, x="hour_band", y="cm_per_ord_equal_hr", color="status",
                color_discrete_map={"Profitable": COLOR_PROFIT, "Loss-Making": COLOR_LOSS},
                text=hb_tbl["cm_per_ord_equal_hr"].map(lambda v: f"₹{v:.1f}"),
            )
            fig_hb.update_traces(marker_line_color="#FFFFFF", marker_line_width=0.8, textposition="outside", textfont_size=10)
            fig_hb.add_hline(y=0, line_dash="dash", line_color="#0F172A", line_width=1.4)
            style_chart(fig_hb, title="CM / Order by Hour Band (Equal-Hour Fixed Cost)", x_title="IST Hour Band", y_title="CM per Order (₹)")
            fig_hb.update_xaxes(tickangle=-22)
            fig_hb.update_yaxes(tickprefix="₹", range=[-155, 125])
            st.plotly_chart(fig_hb, width="stretch")

        st.markdown("**All 16 Night-Enabled Stores — Unit Economics**")
        st.dataframe(tables["ue_by_store_night"].round(2), width="stretch", hide_index=True)

    with tab3:
        st.subheader("Free-Delivery Experiment (n = 42,000 assigned users · SRM p = 0.34 ✅)")
        col_e1, col_e2, col_e3, col_e4 = st.columns(4)
        col_e1.metric("Headline Lift (Orders/User)", "+14.86%", "0.7467 vs 0.6501 (p=1.7e-10)")
        col_e2.metric("Week 8 Lift (Novelty Gone!)", "-0.03%", "p = 0.994 (not sig.)", delta_color="off")
        col_e3.metric("Night Var CM / User", "-₹12.48", "₹27.82 vs ₹40.30 (-31%)", delta_color="inverse")
        col_e4.metric("Night Conversion Rate", "+0.35 pp", "21.53% vs 21.18% (p=0.38)", delta_color="off")

        wk = tables["exp_weekly_novelty"]
        cl, cr = st.columns(2)
        with cl:
            fig_nov = go.Figure()
            fig_nov.add_trace(go.Scatter(
                x=list(wk["launch_week"]) + list(wk["launch_week"])[::-1],
                y=list(wk["ci95_hi_pct"]) + list(wk["ci95_lo_pct"])[::-1],
                fill="toself", fillcolor="rgba(13,148,136,0.16)", line=dict(color="rgba(0,0,0,0)"),
                name="95% Confidence Band",
            ))
            fig_nov.add_trace(go.Scatter(
                x=wk["launch_week"], y=wk["lift_pct"], mode="lines+markers+text",
                text=wk["lift_pct"].map(lambda v: f"{v:.1f}%"), textposition="top center",
                textfont=dict(size=10, color="#0F172A"),
                marker=dict(size=9, color=COLOR_NIGHT, line=dict(color="#FFFFFF", width=1.5)),
                line=dict(color=COLOR_NIGHT, width=3), name="Weekly Lift %",
            ))
            fig_nov.add_hline(y=0, line_dash="dash", line_color="#0F172A", line_width=1.4)
            style_chart(fig_nov, title="Weekly Order Lift % (Decays −4.26 pp/wk, p=0.002)", x_title="Launch Week (1–8)", y_title="Order Lift vs Control (%)")
            fig_nov.update_xaxes(dtick=1)
            fig_nov.update_yaxes(ticksuffix="%", range=[-15, 55])
            st.plotly_chart(fig_nov, width="stretch")

        with cr:
            fig_m = px.bar(
                wk, x="launch_week", y="var_cm_diff_per_u",
                text=wk["var_cm_diff_per_u"].map(lambda v: f"₹{v:.2f}"),
            )
            fig_m.update_traces(marker_color=COLOR_LOSS, marker_line_color="#FFFFFF", marker_line_width=0.8, textposition="outside", textfont_size=10)
            fig_m.add_hline(y=0, line_dash="dash", line_color="#0F172A", line_width=1.4)
            style_chart(fig_m, title="Weekly Margin Diff / User (Free − Control)", x_title="Launch Week (1–8)", y_title="Variable CM Diff / User (₹)", show_legend=False)
            fig_m.update_xaxes(dtick=1)
            fig_m.update_yaxes(tickprefix="₹", range=[-2.7, 0.3])
            st.plotly_chart(fig_m, width="stretch")

        st.markdown("**Full Treatment Effects Table (Intent-to-Treat)**")
        st.dataframe(tables["exp_treatment_effects"], width="stretch", hide_index=True)

    with tab4:
        st.subheader("Bonus 1: Do Night Users Order More During the Day?")
        st.info(
            "**No — night users do NOT order more during the day.** "
            "Naive post-day orders are identical (3.439 vs 3.437, p = 0.96), the **DiD** estimate is "
            "**−0.053 orders/user** (95% CI [−0.114, +0.008], p = 0.089 — slight non-significant dip), "
            "and the **causal A/B check** confirms free delivery had **no significant** spillover on day orders (+0.039 DiD, p = 0.125)."
        )
        st.dataframe(tables["bonus_halo_tiers"].round(3), width="stretch", hide_index=True)

        st.subheader("Bonus 2: 4-Week Night Demand Forecast (Weeks 17–20)")
        fc = tables["bonus_forecast_daily"]
        act = fc[fc["type"] == "actual"]
        prd = fc[fc["type"] == "forecast"]
        fig_fc = go.Figure()
        fig_fc.add_trace(go.Scatter(
            x=act["order_date_ist"], y=act["orders"], name="Actual Orders",
            line=dict(color=COLOR_DAY, width=2.4),
        ))
        fig_fc.add_trace(go.Scatter(
            x=prd["order_date_ist"], y=prd["forecast_orders"], name="Forecast",
            line=dict(color=COLOR_NIGHT, dash="dash", width=2.6),
        ))
        fig_fc.add_trace(go.Scatter(
            x=list(prd["order_date_ist"]) + list(prd["order_date_ist"])[::-1],
            y=list(prd["pi95_hi"]) + list(prd["pi95_lo"])[::-1],
            fill="toself", fillcolor="rgba(13,148,136,0.16)", line=dict(color="rgba(0,0,0,0)"),
            name="95% Prediction Band",
        ))
        fig_fc.add_hline(
            y=16 * 47.2, line_dash="dot", line_color=COLOR_LOSS, line_width=2,
            annotation_text="Network Break-Even (~755 orders/night)",
            annotation_position="top left",
            annotation_font=dict(color=COLOR_LOSS, size=11),
        )
        style_chart(fig_fc, title="4-Week Daily Night Demand Forecast (Weeks 17–20)", x_title="Date (IST)", y_title="Night Orders per Day", height=420)
        st.plotly_chart(fig_fc, width="stretch")

        c_f1, c_f2 = st.columns(2)
        with c_f1:
            st.markdown("**City-Level 4-Week Forecast vs Break-Even**")
            st.dataframe(tables["bonus_forecast_by_city"], width="stretch", hide_index=True)
        with c_f2:
            st.markdown("**Model Backtest (Holdout Weeks 15–16)**")
            st.dataframe(tables["bonus_forecast_backtest"], width="stretch", hide_index=True)

    with tab5:
        st.subheader("💬 Ask the Data (Live SQL Chat)")
        st.caption("Ask a natural-language question — this runs a real read-only SQL query and shows both the answer and SQL.")

        preset_qs = [
            "Choose a sample question…",
            "Which city lost the most money at night?",
            "What is the night vs day contribution margin per order?",
            "How many delivered orders are there after cleaning?",
            "What is the night repeat rate?",
            "What is the free delivery experiment lift?",
            "Which store has the best night margin?",
            "What is the refund rate for night vs day?",
            "How many UTC rows were in raw data?",
        ]
        picked = st.selectbox("Quick questions", preset_qs)
        user_q = st.text_input("Or type your own question:", value="" if picked == preset_qs[0] else picked)

        def route_sql(q_text: str):
            ql = q_text.lower()
            if any(k in ql for k in ["worst city", "lost the most", "most negative", "city margin", "city"]):
                return (
                    "Night contribution margin by city (including fixed ₹2,300/store-night cost):",
                    """WITH cf AS (SELECT city, SUM(night_store_cost) AS fc FROM store_nights GROUP BY city),
co AS (SELECT city_clean AS city, COUNT(*) AS orders, SUM(0.22*(gmv-discount)+delivery_fee) AS rev,
       SUM(rider_cost_per_order) AS rider, SUM(packaging_cost) AS pack
       FROM delivered_orders WHERE since_launch=1 AND is_night=1 GROUP BY city_clean)
SELECT co.city, co.orders, ROUND((co.rev-co.rider-co.pack-cf.fc)/co.orders, 2) AS cm_per_order,
       ROUND(co.rev-co.rider-co.pack-cf.fc, 2) AS total_cm_inr
FROM co JOIN cf ON co.city=cf.city ORDER BY cm_per_order ASC;""",
                )
            if any(k in ql for k in ["store", "best store", "worst store"]):
                return (
                    "Night store profitability (all 16 night-enabled stores since launch):",
                    """WITH sf AS (SELECT store_id, SUM(night_store_cost) AS fc FROM store_nights GROUP BY store_id),
so AS (SELECT store_id, city_clean AS city, COUNT(*) AS orders,
       SUM(0.22*(gmv-discount)+delivery_fee-rider_cost_per_order-packaging_cost) AS var_cm
       FROM delivered_orders WHERE since_launch=1 AND is_night=1 GROUP BY store_id, city_clean)
SELECT so.store_id, so.city, so.orders, ROUND(so.var_cm - sf.fc, 2) AS total_cm,
       ROUND((so.var_cm - sf.fc)/so.orders, 2) AS cm_per_order
FROM so JOIN sf ON so.store_id=sf.store_id ORDER BY cm_per_order DESC;""",
                )
            if any(k in ql for k in ["repeat", "habit", "2 or more"]):
                return (
                    "Night repeat rate since launch:",
                    """WITH c AS (SELECT customer_id, COUNT(*) AS n FROM delivered_orders
           WHERE since_launch=1 AND is_night=1 GROUP BY customer_id)
SELECT COUNT(*) AS night_customers, SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0*SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)/COUNT(*), 2) AS repeat_rate_pct FROM c;""",
                )
            if any(k in ql for k in ["experiment", "free delivery", "lift", "control", "a/b"]):
                return (
                    "Free-delivery experiment (night orders per assigned user since launch):",
                    """WITH un AS (SELECT e.customer_id, e.experiment_group, COUNT(d.order_id) AS n
            FROM experiment_assignment e
            LEFT JOIN delivered_orders d ON e.customer_id=d.customer_id AND d.since_launch=1 AND d.is_night=1
            GROUP BY e.customer_id, e.experiment_group)
SELECT experiment_group, COUNT(*) AS users, SUM(n) AS night_orders,
       ROUND(1.0*SUM(n)/COUNT(*), 6) AS orders_per_user
FROM un GROUP BY experiment_group ORDER BY experiment_group DESC;""",
                )
            if any(k in ql for k in ["refund"]):
                return (
                    "Refund rate by time band since launch:",
                    """SELECT time_band, ROUND(SUM(gmv), 2) AS gross_gmv, ROUND(SUM(refund_amount), 2) AS refunded_gmv,
       ROUND(100.0*SUM(refund_amount)/SUM(gmv), 2) AS refund_rate_gmv_pct
FROM delivered_orders WHERE since_launch=1 GROUP BY time_band;""",
                )
            if any(k in ql for k in ["utc", "timezone", "legacy"]):
                return (
                    "Raw rows stamped in UTC (from M1 audit):",
                    "SELECT 102224 AS raw_utc_rows, 'legacy_pos' AS source_system;",
                )
            if any(k in ql for k in ["duplicate", "clean", "total delivered", "how many delivered"]):
                return (
                    "Delivered orders after cleaning (all 16 weeks) & raw duplicate count:",
                    """SELECT (SELECT COUNT(*) FROM delivered_orders) AS clean_delivered_orders,
       3702 AS raw_duplicates_removed;""",
                )
            if any(k in ql for k in ["margin", "profit", "night vs day", "unit"]):
                return (
                    "Contribution margin per order — Night vs Day since launch:",
                    """WITH ns AS (SELECT SUM(night_store_cost) AS fc FROM store_nights),
oa AS (SELECT time_band, is_night, COUNT(*) AS orders,
       SUM(0.22*(gmv-discount)+delivery_fee) AS rev,
       SUM(rider_cost_per_order) AS rider, SUM(packaging_cost) AS pack
       FROM delivered_orders WHERE since_launch=1 GROUP BY time_band, is_night)
SELECT oa.time_band, oa.orders,
       ROUND((oa.rev-oa.rider-oa.pack-CASE WHEN oa.is_night=1 THEN ns.fc ELSE 0 END)/oa.orders, 2) AS cm_per_order,
       ROUND(oa.rev-oa.rider-oa.pack-CASE WHEN oa.is_night=1 THEN ns.fc ELSE 0 END, 2) AS total_cm_inr
FROM oa CROSS JOIN ns;""",
                )
            return (
                "Summary KPIs by time band since launch:",
                """SELECT time_band, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov,
       ROUND(100.0*AVG(on_time), 2) AS on_time_pct, ROUND(SUM(net_gmv), 2) AS net_gmv
FROM delivered_orders WHERE since_launch=1 GROUP BY time_band;""",
            )

        if user_q.strip():
            desc, sql_q = route_sql(user_q)
            st.markdown(f"**{desc}**")
            conn = get_sqlite_conn()
            res_df = pd.read_sql_query(sql_q, conn)
            st.dataframe(res_df, width="stretch", hide_index=True)
            with st.expander("View executed SQL"):
                st.code(sql_q, language="sql")
