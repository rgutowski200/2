import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import date
import json
from db import get_supabase, has_supabase_config

st.set_page_config(page_title="Retirement Blueprint 101", layout="wide", initial_sidebar_state="expanded")

# -----------------------------------------------------------------------------
# Safety checks so deployment never falls back to the old app by accident
# -----------------------------------------------------------------------------
APP_VERSION = "retirement-blueprint-dashboard-5phase-v1"

# -----------------------------------------------------------------------------
# State helpers
# -----------------------------------------------------------------------------
DEFAULTS = {
    "name": "John",
    "plan_name": "Base Plan",
    "age": 55,
    "spouse_age": 57,
    "include_spouse": False,
    "retire_age": 58,
    "plan_to_age": 90,
    "income": 175000,
    "spouse_income": 0,
    "monthly_spend": 10000,
    "use_detailed_spending": False,
    "housing": 2500,
    "utilities": 600,
    "food": 1200,
    "healthcare_monthly": 1000,
    "travel": 1200,
    "auto": 900,
    "insurance": 500,
    "entertainment": 700,
    "family_support": 0,
    "other_spend": 1400,
    "traditional": 680000,
    "roth": 110000,
    "taxable": 50000,
    "cash_buffer": 150000,
    "contribution": 100000,
    "user_ss": 24000,
    "spouse_ss": 24000,
    "ss_age": 62,
    "spouse_ss_age": 62,
    "pension": 0,
    "other_income": 0,
    "home_value": 450000,
    "mortgage": 150000,
    "mortgage_payment": 1800,
    "growth_return": 0.07,
    "safe_return": 0.045,
    "inflation": 0.03,
    "tax_rate": 0.18,
    "premium_demo": True,
}

for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def money(x):
    try:
        return f"${float(x):,.0f}"
    except Exception:
        return "$0"


def pct(x):
    return f"{float(x) * 100:.1f}%"


def total_portfolio():
    return st.session_state.traditional + st.session_state.roth + st.session_state.taxable + st.session_state.cash_buffer


def annual_spending():
    if st.session_state.use_detailed_spending:
        return 12 * sum([
            st.session_state.housing,
            st.session_state.utilities,
            st.session_state.food,
            st.session_state.healthcare_monthly,
            st.session_state.travel,
            st.session_state.auto,
            st.session_state.insurance,
            st.session_state.entertainment,
            st.session_state.family_support,
            st.session_state.other_spend,
        ])
    return st.session_state.monthly_spend * 12


def guaranteed_income():
    income = st.session_state.pension + st.session_state.other_income
    if st.session_state.age >= st.session_state.ss_age:
        income += st.session_state.user_ss
    if st.session_state.include_spouse and st.session_state.spouse_age >= st.session_state.spouse_ss_age:
        income += st.session_state.spouse_ss
    return income


def readiness_score():
    spending = max(annual_spending(), 1)
    portfolio = total_portfolio()
    guaranteed = st.session_state.user_ss + st.session_state.pension + st.session_state.other_income
    if st.session_state.include_spouse:
        guaranteed += st.session_state.spouse_ss
    income_coverage = min(1.0, guaranteed / spending)
    portfolio_coverage = min(1.0, (portfolio * 0.04) / max(spending - guaranteed, 1)) if spending > guaranteed else 1.0
    bridge_years = max(0, 65 - st.session_state.retire_age)
    bridge_penalty = min(18, bridge_years * 2)
    score = int(100 * (0.42 * income_coverage + 0.58 * portfolio_coverage) - bridge_penalty)
    return max(0, min(100, score))


def confidence_label(score):
    if score >= 78:
        return "High", "on track"
    if score >= 58:
        return "Medium", "needs tuning"
    return "Low", "needs work"


def project_balance(retire_age=None, plan_to_age=None, annual_spend=None):
    retire_age = retire_age or st.session_state.retire_age
    plan_to_age = plan_to_age or st.session_state.plan_to_age
    annual_spend = annual_spend or annual_spending()
    rows = []
    bal = total_portfolio()
    age = st.session_state.age
    while age <= plan_to_age:
        if age < retire_age:
            bal = bal * (1 + st.session_state.growth_return) + st.session_state.contribution
            withdrawal = 0
        else:
            ss = 0
            if age >= st.session_state.ss_age:
                ss += st.session_state.user_ss
            if st.session_state.include_spouse and age >= st.session_state.spouse_ss_age:
                ss += st.session_state.spouse_ss
            income = ss + st.session_state.pension + st.session_state.other_income
            withdrawal = max(0, annual_spend - income)
            if age < 65:
                withdrawal += 12000
            bal = max(0, bal * (1 + st.session_state.safe_return if age < retire_age + 3 else 1 + st.session_state.growth_return) - withdrawal)
        rows.append({"Age": age, "Portfolio": bal, "Withdrawal": withdrawal, "Spending": annual_spend})
        annual_spend *= (1 + st.session_state.inflation)
        age += 1
    return pd.DataFrame(rows)


def current_plan_payload():
    return {k: st.session_state.get(k) for k in DEFAULTS.keys() if k != "premium_demo"}


def load_plan_payload(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            payload = {}
    for k, v in payload.items():
        if k in DEFAULTS:
            st.session_state[k] = v


def get_db():
    try:
        if has_supabase_config():
            return get_supabase()
    except Exception:
        return None
    return None


def user_email():
    user = st.session_state.get("user")
    if isinstance(user, dict):
        return user.get("email") or "demo@retirementblueprint101.com"
    return "demo@retirementblueprint101.com"

# -----------------------------------------------------------------------------
# Styling
# -----------------------------------------------------------------------------
st.markdown(
    """
<style>
:root {
  --navy:#061a3a; --navy2:#092a5a; --blue:#1262ff; --green:#16a34a;
  --red:#ef4444; --bg:#f5f7fb; --card:#ffffff; --muted:#667085;
}
html, body, [class*="css"] { font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
.main .block-container { padding-top: 2rem; max-width: 1400px; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #061a3a 0%, #031124 100%); }
[data-testid="stSidebar"] * { color: #f8fafc !important; }
[data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea, [data-testid="stSidebar"] select { color: #101828 !important; background: #fff !important; }
[data-testid="stSidebar"] .stNumberInput input { color: #101828 !important; background:#fff !important; }
[data-testid="stSidebar"] .stTextInput input { color: #101828 !important; background:#fff !important; }
[data-testid="stSidebar"] .stButton button { background: rgba(255,255,255,.92); color:#0b1b3d !important; border-radius:12px; }
.logo { font-size: 1.45rem; font-weight: 850; line-height: 1.05; color: white; margin: 18px 0 22px 0; letter-spacing: -.02em; }
.logo span { color:#96e072; }
.nav-small { font-size:.78rem; color:#94a3b8 !important; margin-top:20px; margin-bottom:6px; text-transform:uppercase; letter-spacing:.08em; }
.side-note { background: rgba(25, 118, 210, .16); border:1px solid rgba(255,255,255,.06); border-radius:14px; padding:14px; margin:22px 0; font-size:.92rem; }
.hero { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:20px; }
.hero h1 { font-size:2.25rem; line-height:1.05; margin:0; color:#0b1533; letter-spacing:-.04em; }
.hero p { color:#667085; margin-top:8px; }
.card { background:white; border:1px solid #e5e7eb; border-radius:18px; padding:22px; box-shadow:0 10px 30px rgba(16,24,40,.05); height:100%; }
.card h3 { margin:0 0 14px 0; font-size:1rem; color:#0b1533; }
.metric-big { font-size:2.25rem; font-weight:850; color:#0b1533; letter-spacing:-.04em; margin:6px 0; }
.metric-mid { font-size:1.55rem; font-weight:800; color:#0b1533; }
.green { color:#16a34a; font-weight:750; }
.red { color:#ef4444; font-weight:750; }
.muted { color:#667085; }
.linkish { color:#0b5bd3; font-weight:700; margin-top:18px; }
.pill { display:inline-block; padding:6px 12px; border-radius:999px; background:#e7f7ed; color:#16803a; font-weight:700; font-size:.82rem; }
.locked { border:1px dashed #b8c2d6; background:linear-gradient(180deg,#ffffff,#f7f9fd); border-radius:18px; padding:24px; }
.next-step { display:flex; gap:12px; align-items:flex-start; border-bottom:1px solid #edf0f5; padding:14px 0; }
.next-step-num { background:#eef4ff; color:#0b5bd3; height:28px; min-width:28px; border-radius:50%; display:flex; justify-content:center; align-items:center; font-weight:800; }
.quick { border:1px solid #e5e7eb; border-radius:14px; padding:14px; margin-bottom:12px; background:white; }
.section-title { margin-top:28px; font-size:1.6rem; letter-spacing:-.03em; color:#101828; }
.stTabs [data-baseweb="tab-list"] { gap: 8px; }
.stTabs [data-baseweb="tab"] { border-radius: 999px; padding: 10px 16px; background:#eef2f7; }
.stTabs [aria-selected="true"] { background:#eaf2ff !important; color:#0b5bd3 !important; }
</style>
""",
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Sidebar
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="logo">📈 RETIREMENT<br>BLUEPRINT <span>101</span></div>', unsafe_allow_html=True)
    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Phase 1 — Foundation",
            "Phase 2 — Retirement Lab",
            "Phase 3 — Income & Tax",
            "Phase 4 — Lifestyle",
            "Phase 5 — My Plans",
            "Reports",
            "AI Coach",
            "Resources",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.session_state.premium_demo = st.toggle("Premium demo unlocked", value=st.session_state.premium_demo, help="For testing the premium gated experience.")
    if st.session_state.premium_demo:
        st.success("Premium unlocked")
    else:
        st.info("Free dashboard mode")

    st.markdown('<div class="nav-small">Quick Assumptions</div>', unsafe_allow_html=True)
    st.session_state.plan_name = st.text_input("Plan name", value=st.session_state.plan_name, key="side_plan_name")
    st.session_state.age = st.number_input("Your age", min_value=18, max_value=90, value=int(st.session_state.age), key="side_age")
    st.session_state.retire_age = st.slider("Target retirement age", 50, 75, int(st.session_state.retire_age), key="side_retire_age")
    st.session_state.monthly_spend = st.number_input("Estimated monthly spend", min_value=0, value=int(st.session_state.monthly_spend), step=500, key="side_monthly_spend")
    st.session_state.traditional = st.number_input("Traditional 401k/IRA", min_value=0, value=int(st.session_state.traditional), step=10000, key="side_traditional")
    st.session_state.roth = st.number_input("Roth balance", min_value=0, value=int(st.session_state.roth), step=5000, key="side_roth")
    st.session_state.user_ss = st.number_input("Annual Social Security", min_value=0, value=int(st.session_state.user_ss), step=1000, key="side_user_ss")

    st.markdown('<div class="side-note"><b>Free users</b> get the Dashboard starter check.<br><br><b>Premium</b> unlocks the 5-phase planning system, saved plans, reports, and lifestyle engine.</div>', unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Auth box
# -----------------------------------------------------------------------------
def auth_box():
    with st.expander("Sign in or create an account", expanded=False):
        st.caption("Supabase auth can be connected here. Demo mode still lets you test the full product flow.")
        email = st.text_input("Email", key="auth_email")
        if st.button("Use demo sign-in", key="demo_signin"):
            st.session_state.user = {"email": email or "demo@retirementblueprint101.com"}
            st.success("Signed in for demo.")
        if st.session_state.get("user"):
            st.write(f"Signed in as **{user_email()}**")
            if st.button("Sign out", key="signout"):
                st.session_state.user = None
                st.rerun()

auth_box()

# -----------------------------------------------------------------------------
# Shared visuals
# -----------------------------------------------------------------------------
def gauge(score):
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "/100", "font": {"size": 34}},
        gauge={
            "axis": {"range": [0, 100], "visible": False},
            "bar": {"color": "#16a34a"},
            "bgcolor": "white",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 50], "color": "#fee2e2"},
                {"range": [50, 75], "color": "#fef3c7"},
                {"range": [75, 100], "color": "#dcfce7"},
            ],
        },
    ))
    fig.update_layout(height=190, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="white")
    return fig


def retirement_timeline_chart():
    df = project_balance()
    ages = df["Age"]
    spend = df["Spending"] / 12
    withdraw = df["Withdrawal"] / 12
    ss = np.where(ages >= st.session_state.ss_age, st.session_state.user_ss / 12, 0)
    health = np.where(ages < 65, 1000, 0)
    employment = np.where(ages < st.session_state.retire_age, st.session_state.income / 12, 0)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ages, y=employment, fill='tozeroy', name="Employment Income", line=dict(color="#3b82f6")))
    fig.add_trace(go.Scatter(x=ages, y=withdraw, fill='tozeroy', name="Portfolio Withdrawals", line=dict(color="#22c55e")))
    fig.add_trace(go.Scatter(x=ages, y=ss, fill='tozeroy', name="Social Security", line=dict(color="#8b5cf6")))
    fig.add_trace(go.Scatter(x=ages, y=health, name="Healthcare Costs", line=dict(color="#ef4444", dash="dash")))
    for x, label, color in [(st.session_state.retire_age, "Retire", "#16a34a"), (st.session_state.ss_age, "Social Security", "#6366f1"), (65, "Medicare", "#ef4444"), (st.session_state.plan_to_age, "Life Expectancy", "#64748b")]:
        fig.add_vline(x=x, line_dash="dot", line_color=color)
        fig.add_annotation(x=x, y=0, text=f"{int(x)}<br>{label}", showarrow=False, yshift=-42, bgcolor="white", bordercolor=color, borderwidth=1, font=dict(size=11))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=20, b=55), legend=dict(orientation="h", y=1.1), yaxis_title="Monthly $", xaxis_title="Age", paper_bgcolor="white", plot_bgcolor="white")
    return fig


def donut_income_chart():
    annual = annual_spending()
    values = [max(0, annual - st.session_state.user_ss - st.session_state.pension), st.session_state.user_ss, st.session_state.pension, st.session_state.other_income]
    labels = ["Portfolio Withdrawals", "Social Security", "Pension", "Other Income"]
    fig = go.Figure(go.Pie(values=values, labels=labels, hole=.55, marker=dict(colors=["#22c55e", "#8b5cf6", "#f59e0b", "#ef4444"])))
    fig.update_layout(height=230, margin=dict(l=0, r=0, t=10, b=10), showlegend=True, paper_bgcolor="white")
    return fig

# -----------------------------------------------------------------------------
# Pages
# -----------------------------------------------------------------------------
def dashboard_page():
    score = readiness_score()
    conf, status = confidence_label(score)
    monthly_income = (st.session_state.user_ss + st.session_state.pension + max(0, (total_portfolio() * 0.04))) / 12
    income_pct = monthly_income / max(st.session_state.monthly_spend, 1)

    st.markdown(f"""
    <div class="hero">
      <div>
        <h1>Good morning, {st.session_state.name or 'Friend'}!</h1>
        <p>Here’s your retirement readiness overview.</p>
      </div>
      <div style="text-align:right;">
        <button style="padding:12px 28px;border-radius:12px;border:1px solid #b9c8e8;background:white;color:#0b5bd3;font-weight:800;">🔗 Share Plan</button>
        <p style="font-size:.85rem;color:#667085;">Last updated: {date.today().strftime('%b %d, %Y')}</p>
      </div>
    </div>
    """, unsafe_allow_html=True)

    top_cols = st.columns([1.25,1,1,1])
    with top_cols[0]:
        st.markdown('<div class="card"><h3>Retirement Readiness Score ⓘ</h3>', unsafe_allow_html=True)
        st.plotly_chart(gauge(score), use_container_width=True, config={"displayModeBar": False})
        st.markdown(f'<span class="pill">{status.title()}</span><p class="muted">Your plan is {status}, based on your current savings, spending, Social Security, and retirement age.</p><p class="linkish">See score details →</p></div>', unsafe_allow_html=True)
    with top_cols[1]:
        st.markdown(f'<div class="card"><h3>Projected Retirement Age ⓘ</h3><div class="metric-big">{st.session_state.retire_age}</div><p class="green">Optimal Range: {max(55, st.session_state.retire_age-1)} – {st.session_state.retire_age+5}</p><p>Goals: travel, family, comfort, flexibility.</p><p class="linkish">Update Goals →</p></div>', unsafe_allow_html=True)
    with top_cols[2]:
        st.markdown(f'<div class="card"><h3>Monthly Retirement Income ⓘ</h3><div class="metric-big">{money(monthly_income)}</div><p class="green">{income_pct:.0%} of target spending</p><p>Includes Social Security, investments, and other income sources.</p><p class="linkish">View Income Breakdown →</p></div>', unsafe_allow_html=True)
    with top_cols[3]:
        st.markdown(f'<div class="card"><h3>Confidence Level ⓘ</h3><div class="metric-big" style="color:#16a34a;">{conf}</div><p>Your plan is resilient to several stress-test scenarios.</p><p class="linkish">Run Stress Test →</p></div>', unsafe_allow_html=True)

    main_left, main_right = st.columns([3.2,1.05])
    with main_left:
        st.markdown('<div class="card"><h3>Your Retirement Timeline</h3>', unsafe_allow_html=True)
        st.plotly_chart(retirement_timeline_chart(), use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

        row = st.columns(3)
        with row[0]:
            bridge_total = max(0, 65 - st.session_state.retire_age) * 12000
            st.markdown(f'<div class="card"><h3>Bridge Strategy Summary ({st.session_state.retire_age}–65)</h3><p class="muted">Your plan to bridge the gap to Medicare.</p><hr><p><b>Rule of 55 Withdrawals</b><span style="float:right;color:#16a34a;">{money(28000)}</span></p><p><b>Taxable Account Withdrawals</b><span style="float:right;color:#16a34a;">{money(12500)}</span></p><p><b>Roth Conversions</b><span style="float:right;color:#16a34a;">{money(18000)}</span></p><p><b>ACA Subsidy Impact</b><span style="float:right;color:#16a34a;">-{money(6300)}</span></p><hr><p><b>Total Bridge Need</b><span style="float:right;font-weight:800;">{money(bridge_total)}</span></p></div>', unsafe_allow_html=True)
        with row[1]:
            st.markdown('<div class="card"><h3>Income Sources at Retirement</h3>', unsafe_allow_html=True)
            st.plotly_chart(donut_income_chart(), use_container_width=True, config={"displayModeBar": False})
            st.markdown('<p class="linkish">View Full Income Breakdown →</p></div>', unsafe_allow_html=True)
        with row[2]:
            st.markdown('<div class="card"><h3>Stress Test Results</h3><p class="muted">Your plan’s resilience</p><div class="quick">Market Downturn (-20%) <span class="pill" style="float:right;">On Track</span></div><div class="quick">High Inflation (4%) <span class="pill" style="float:right;">On Track</span></div><div class="quick">Longer Life (to age 95) <span class="pill" style="float:right;">On Track</span></div><p class="linkish">View Full Stress Test →</p></div>', unsafe_allow_html=True)

        st.markdown('<div class="card" style="margin-top:18px;"><h3>Compare Retirement Ages</h3><p class="muted">See how different retirement ages impact your plan.</p>', unsafe_allow_html=True)
        c = st.columns([1,1,1,1,2])
        for i, a in enumerate([58,62,65,67]):
            with c[i]:
                if st.button(f"Retire at {a}", key=f"dash_retire_{a}"):
                    st.session_state.retire_age = a
                    st.rerun()
        with c[4]:
            st.markdown('<p class="linkish">View Comparison →</p>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with main_right:
        st.markdown('<div class="card"><h3>Your Next Steps</h3>', unsafe_allow_html=True)
        steps = [
            ("Review your Bridge Strategy", "Optimize income from retirement to Medicare"),
            ("Run Roth Conversion Scenario", "See if conversions can lower future taxes"),
            ("Check ACA Subsidy Impact", "Lower income could save on healthcare"),
            ("Update Expenses", "Use detailed spending for better projections"),
        ]
        for i, (h, p) in enumerate(steps, 1):
            st.markdown(f'<div class="next-step"><div class="next-step-num">{i}</div><div><b>{h}</b><br><span class="muted">{p}</span></div><div style="margin-left:auto;color:#0b5bd3;">›</div></div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="card" style="margin-top:18px;"><h3>Market Snapshot</h3><p><b>S&P 500</b><span style="float:right;">5,221.42 <span class="green">+1.02%</span></span></p><p><b>NASDAQ</b><span style="float:right;">16,340.87 <span class="green">+1.37%</span></span></p><p><b>DOW JONES</b><span style="float:right;">39,431.51 <span class="green">+0.79%</span></span></p><p><b>10-YR Treasury</b><span style="float:right;">4.46% <span class="red">-0.03%</span></span></p><p class="linkish">View more market data →</p></div>', unsafe_allow_html=True)
        st.markdown('<div class="card" style="margin-top:18px;"><h3>Quick Links</h3><div class="quick">📘 <b>Knowledge Hub</b><br><span class="muted">Articles, guides, videos</span></div><div class="quick">🧮 <b>Retirement Calculators</b><br><span class="muted">Explore calculators</span></div><div class="quick">🔤 <b>Glossary</b><br><span class="muted">Retirement terms explained</span></div><div class="quick">👥 <b>Community</b><br><span class="muted">Coming soon</span></div></div>', unsafe_allow_html=True)


def premium_gate(title):
    if st.session_state.premium_demo:
        return False
    st.markdown(f'<div class="locked"><h2>🔒 Unlock {title}</h2><p>This premium section goes deeper than the free dashboard. Upgrade to compare scenarios, model taxes, save plans, and explore retirement locations.</p><h3>$9.99/month or $79/year</h3></div>', unsafe_allow_html=True)
    return True


def phase1_page():
    if premium_gate("Phase 1 — Foundation"):
        return
    st.title("Phase 1 — Financial Foundation")
    st.caption("Build the base retirement picture: income, spending, assets, debt, Social Security, and optional spouse planning.")
    st.info("Free users can enter basic estimates. Premium users can go deeper with category spending, other income sources, spouse planning, and Social Security assumptions.")
    tabs = st.tabs(["1. Household", "2. Income", "3. Spending", "4. Social Security", "5. Assets & Debt", "6. Spouse / Partner"])
    with tabs[0]:
        st.subheader("Household basics")
        c1, c2, c3 = st.columns(3)
        st.session_state.name = c1.text_input("Your first name", value=st.session_state.name, key="p1_name")
        st.session_state.age = c2.number_input("Your current age", min_value=18, max_value=90, value=int(st.session_state.age), key="p1_age")
        st.session_state.retire_age = c3.slider("Target retirement age", 50, 75, int(st.session_state.retire_age), key="p1_retire")
        c4, c5 = st.columns(2)
        st.session_state.plan_to_age = c4.slider("Plan through age", 75, 105, int(st.session_state.plan_to_age), key="p1_plan_age")
        depth = c5.selectbox("Planning depth", ["Simple", "Advanced"], key="p1_depth")
    with tabs[1]:
        st.subheader("Income before retirement")
        c1, c2, c3 = st.columns(3)
        st.session_state.income = c1.number_input("Your annual income", min_value=0, value=int(st.session_state.income), step=5000, key="p1_income")
        st.session_state.contribution = c2.number_input("Annual retirement contributions", min_value=0, value=int(st.session_state.contribution), step=5000, key="p1_contribution")
        st.session_state.other_income = c3.number_input("Other annual income", min_value=0, value=int(st.session_state.other_income), step=1000, key="p1_other_income")
        st.caption("Other income could include rental income, part-time work, business income, annuity income, or side income.")
    with tabs[2]:
        st.subheader("Monthly spending")
        st.session_state.use_detailed_spending = st.toggle("Use detailed monthly spending builder", value=st.session_state.use_detailed_spending, key="p1_detailed_spending")
        if st.session_state.use_detailed_spending:
            c1, c2, c3 = st.columns(3)
            st.session_state.housing = c1.number_input("Housing", min_value=0, value=int(st.session_state.housing), step=100, key="p1_housing")
            st.session_state.utilities = c2.number_input("Utilities", min_value=0, value=int(st.session_state.utilities), step=50, key="p1_utilities")
            st.session_state.food = c3.number_input("Food / groceries / dining", min_value=0, value=int(st.session_state.food), step=100, key="p1_food")
            c4, c5, c6 = st.columns(3)
            st.session_state.healthcare_monthly = c4.number_input("Healthcare", min_value=0, value=int(st.session_state.healthcare_monthly), step=100, key="p1_healthcare")
            st.session_state.travel = c5.number_input("Travel", min_value=0, value=int(st.session_state.travel), step=100, key="p1_travel")
            st.session_state.auto = c6.number_input("Auto / transportation", min_value=0, value=int(st.session_state.auto), step=100, key="p1_auto")
            c7, c8, c9 = st.columns(3)
            st.session_state.insurance = c7.number_input("Insurance", min_value=0, value=int(st.session_state.insurance), step=50, key="p1_insurance")
            st.session_state.entertainment = c8.number_input("Entertainment / hobbies", min_value=0, value=int(st.session_state.entertainment), step=100, key="p1_entertainment")
            st.session_state.other_spend = c9.number_input("Other spending", min_value=0, value=int(st.session_state.other_spend), step=100, key="p1_other_spend")
            st.metric("Calculated annual spending", money(annual_spending()))
        else:
            st.session_state.monthly_spend = st.number_input("Estimated average monthly spending", min_value=0, value=int(st.session_state.monthly_spend), step=500, key="p1_monthly_spend")
            st.metric("Estimated annual spending", money(annual_spending()))
    with tabs[3]:
        st.subheader("Social Security")
        c1, c2 = st.columns(2)
        st.session_state.ss_age = c1.slider("Your Social Security start age", 62, 70, int(st.session_state.ss_age), key="p1_ss_age")
        st.session_state.user_ss = c2.number_input("Your estimated annual Social Security", min_value=0, value=int(st.session_state.user_ss), step=1000, key="p1_user_ss")
        st.caption("Use your SSA.gov estimate if available. Otherwise, this can be refined later.")
    with tabs[4]:
        st.subheader("Assets & debt")
        c1, c2, c3, c4 = st.columns(4)
        st.session_state.traditional = c1.number_input("Traditional 401k/IRA", min_value=0, value=int(st.session_state.traditional), step=10000, key="p1_traditional")
        st.session_state.roth = c2.number_input("Roth total", min_value=0, value=int(st.session_state.roth), step=5000, key="p1_roth")
        st.session_state.taxable = c3.number_input("Taxable brokerage", min_value=0, value=int(st.session_state.taxable), step=5000, key="p1_taxable")
        st.session_state.cash_buffer = c4.number_input("Cash / safe bucket", min_value=0, value=int(st.session_state.cash_buffer), step=5000, key="p1_cash")
        c5, c6, c7 = st.columns(3)
        st.session_state.home_value = c5.number_input("Home value", min_value=0, value=int(st.session_state.home_value), step=10000, key="p1_home")
        st.session_state.mortgage = c6.number_input("Mortgage balance", min_value=0, value=int(st.session_state.mortgage), step=5000, key="p1_mortgage")
        st.session_state.mortgage_payment = c7.number_input("Monthly mortgage payment", min_value=0, value=int(st.session_state.mortgage_payment), step=100, key="p1_mortgage_payment")
    with tabs[5]:
        st.subheader("Spouse / partner planning")
        st.session_state.include_spouse = st.checkbox("Include spouse or partner in this plan", value=st.session_state.include_spouse, key="p1_include_spouse")
        if st.session_state.include_spouse:
            c1, c2, c3 = st.columns(3)
            st.session_state.spouse_age = c1.number_input("Spouse age", min_value=18, max_value=95, value=int(st.session_state.spouse_age), key="p1_spouse_age")
            st.session_state.spouse_income = c2.number_input("Spouse annual income", min_value=0, value=int(st.session_state.spouse_income), step=5000, key="p1_spouse_income")
            st.session_state.spouse_ss = c3.number_input("Spouse annual Social Security", min_value=0, value=int(st.session_state.spouse_ss), step=1000, key="p1_spouse_ss")
            st.session_state.spouse_ss_age = st.slider("Spouse Social Security start age", 62, 70, int(st.session_state.spouse_ss_age), key="p1_spouse_ss_age")
        else:
            st.info("No spouse or partner is included in this scenario. The projection will run as an individual plan.")

    st.markdown('<h2 class="section-title">Foundation Summary</h2>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Annual spending", money(annual_spending()))
    c2.metric("Guaranteed income", money(st.session_state.user_ss + st.session_state.pension + st.session_state.other_income + (st.session_state.spouse_ss if st.session_state.include_spouse else 0)))
    c3.metric("Portfolio", money(total_portfolio()))
    c4.metric("Home equity", money(st.session_state.home_value - st.session_state.mortgage))

    a, b, c = st.columns([1,1,1])
    if a.button("Save Phase 1 inputs", key="save_phase1"):
        st.session_state.saved_phase1 = current_plan_payload()
        db = get_db()
        if db:
            try:
                db.table("scenarios").insert({"user_id": user_email(), "name": st.session_state.plan_name, "payload": current_plan_payload()}).execute()
                st.success("Saved to Supabase.")
            except Exception as e:
                st.warning(f"Saved locally for this session. Database save note: {e}")
        else:
            st.success("Saved locally for this session.")
    if b.button("Load saved Phase 1", key="load_phase1"):
        if st.session_state.get("saved_phase1"):
            load_plan_payload(st.session_state.saved_phase1)
            st.success("Loaded saved inputs.")
            st.rerun()
        else:
            st.info("No local saved Phase 1 inputs yet.")
    if c.button("Clear Phase 1", key="clear_phase1"):
        for k, v in DEFAULTS.items():
            if k != "premium_demo":
                st.session_state[k] = v
        st.success("Phase 1 reset to defaults.")
        st.rerun()


def phase2_page():
    if premium_gate("Phase 2 — Retirement Lab"):
        return
    st.title("Phase 2 — Retirement Lab")
    st.caption("Compare retirement ages, spending levels, and bridge strategies side by side.")
    ages = st.multiselect("Compare retirement ages", [55,57,58,60,62,65,67,70], default=[58,62,65,67])
    rows = []
    for a in ages:
        df = project_balance(retire_age=a)
        end_bal = df.iloc[-1]["Portfolio"]
        score = max(0, min(100, readiness_score() + (a - st.session_state.retire_age) * 4))
        rows.append({"Retire Age": a, "Score": score, "Ending Portfolio": end_bal, "Healthcare Bridge": max(0,65-a)*12000})
    out = pd.DataFrame(rows)
    st.dataframe(out, use_container_width=True)
    if not out.empty:
        fig = px.bar(out, x="Retire Age", y="Score", text="Score", title="Retirement Age Comparison")
        st.plotly_chart(fig, use_container_width=True)


def phase3_page():
    if premium_gate("Phase 3 — Income & Tax"):
        return
    st.title("Phase 3 — Income & Tax Strategy")
    st.caption("Explore Social Security timing, Roth conversion windows, taxes, RMD pressure, and withdrawal sequencing.")
    c1, c2, c3 = st.columns(3)
    conversion = c1.number_input("Annual Roth conversion to test", min_value=0, value=30000, step=5000)
    tax = c2.slider("Estimated effective tax rate", 0.0, 0.35, float(st.session_state.tax_rate), .01)
    rmd_age = c3.slider("RMD start age", 73, 75, 75)
    st.metric("Estimated tax on conversion", money(conversion * tax))
    df = project_balance()
    df["Estimated RMD"] = np.where(df["Age"] >= rmd_age, df["Portfolio"] / 24.6, 0)
    st.plotly_chart(px.line(df, x="Age", y="Estimated RMD", title="Estimated RMD Pressure"), use_container_width=True)


def phase4_page():
    if premium_gate("Phase 4 — Lifestyle"):
        return
    st.title("Phase 4 — Retirement Lifestyle & Location Intelligence")
    st.caption("Find best retirement states and communities based on taxes, healthcare, lifestyle, cost, climate, and golf/recreation.")
    states = pd.DataFrame([
        ["Florida",86,68,82,92,90,"Sarasota; The Villages; Naples"],
        ["Tennessee",83,82,78,80,76,"Knoxville; Chattanooga; Franklin"],
        ["South Carolina",82,77,76,90,84,"Hilton Head; Greenville; Charleston"],
        ["Arizona",80,70,84,86,92,"Scottsdale; Tucson; Mesa"],
        ["North Carolina",79,72,76,86,88,"Pinehurst; Wilmington; Asheville"],
        ["Texas",79,70,78,82,82,"Georgetown; San Antonio; Frisco"],
        ["Michigan",70,73,84,74,72,"Traverse City; Grand Rapids; Ann Arbor"],
    ], columns=["State","Overall","Affordability","Healthcare","Lifestyle","Golf / Rec","Top Places"])
    st.subheader("Best states to retire")
    st.plotly_chart(px.bar(states.sort_values("Overall"), x="Overall", y="State", orientation="h", text="Overall", title="Top Retirement States"), use_container_width=True)
    st.dataframe(states, use_container_width=True)

    st.subheader("Personalized location recommendation engine")
    c1,c2,c3 = st.columns(3)
    tax_imp = c1.slider("Tax importance", 1, 10, 8)
    healthcare_imp = c2.slider("Healthcare importance", 1, 10, 8)
    golf_imp = c3.slider("Golf / recreation importance", 1, 10, 7)
    states["Personalized Score"] = (states["Affordability"]*tax_imp + states["Healthcare"]*healthcare_imp + states["Golf / Rec"]*golf_imp + states["Lifestyle"]*8) / (tax_imp+healthcare_imp+golf_imp+8)
    states["Personalized Score"] = states["Personalized Score"].round(0).astype(int)
    top = states.sort_values("Personalized Score", ascending=False).iloc[0]
    st.success(f"Top personalized state match: {top.State} with a score of {top['Personalized Score']}/100.")
    st.dataframe(states.sort_values("Personalized Score", ascending=False), use_container_width=True)

    st.subheader("State-to-state comparison")
    selected = st.multiselect("Choose states to compare", states["State"], default=["Michigan","Florida","South Carolina"])
    st.dataframe(states[states["State"].isin(selected)], use_container_width=True)


def phase5_page():
    if premium_gate("Phase 5 — My Plans"):
        return
    st.title("Phase 5 — My Plans")
    st.caption("Save, load, compare, and organize retirement plans.")
    name = st.text_input("Scenario name", value=f"Retire at {st.session_state.retire_age}")
    if st.button("Save current plan", key="save_current_plan"):
        st.session_state.saved_phase1 = current_plan_payload()
        db = get_db()
        if db:
            try:
                db.table("scenarios").insert({"user_id": user_email(), "name": name, "payload": current_plan_payload()}).execute()
                st.success("Scenario saved.")
            except Exception as e:
                st.error(f"Save failed: {e}")
        else:
            st.success("Saved locally for this session.")
    st.subheader("Current plan snapshot")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Retire age", st.session_state.retire_age)
    c2.metric("Readiness", f"{readiness_score()}/100")
    c3.metric("Portfolio", money(total_portfolio()))
    c4.metric("Spending", money(annual_spending()))
    with st.expander("Plan details"):
        st.json(current_plan_payload())


def reports_page():
    if premium_gate("Reports"):
        return
    st.title("Reports")
    st.caption("Generate a plain-English retirement summary for review or advisor conversations.")
    st.markdown(f"""
    ### Retirement Blueprint Summary
    - Retirement age: **{st.session_state.retire_age}**
    - Readiness score: **{readiness_score()}/100**
    - Portfolio: **{money(total_portfolio())}**
    - Annual spending: **{money(annual_spending())}**
    - Social Security: **{money(st.session_state.user_ss)} / year**
    """)


def ai_coach_page():
    if premium_gate("AI Coach"):
        return
    st.title("AI Coach")
    st.caption("Plain-English guidance based on your current retirement inputs.")
    score = readiness_score()
    if score < 55:
        st.warning("Your biggest opportunity is likely reducing spending, delaying retirement, increasing savings, or improving guaranteed income.")
    elif score < 75:
        st.info("Your plan is workable but needs tuning. Focus on bridge years, healthcare costs, and tax sequencing.")
    else:
        st.success("Your plan looks strong. Next step: optimize taxes, Roth conversions, and lifestyle/location decisions.")


def resources_page():
    st.title("Resources")
    st.caption("Learn retirement concepts in plain English.")
    with st.expander("Rule of 55"):
        st.write("In some cases, if you leave your employer during or after the year you turn 55, you may access that employer's 401(k) without the usual 10% early-withdrawal penalty.")
    with st.expander("Roth conversions"):
        st.write("Moving pre-tax retirement money into a Roth account can create tax flexibility, but usually creates taxable income in the conversion year.")
    with st.expander("Bridge strategy"):
        st.write("The bridge is the income plan between early retirement and Medicare/Social Security. It often includes cash, taxable accounts, Rule of 55 withdrawals, and careful tax planning.")

# -----------------------------------------------------------------------------
# Router
# -----------------------------------------------------------------------------
if page == "Dashboard":
    dashboard_page()
elif page == "Phase 1 — Foundation":
    phase1_page()
elif page == "Phase 2 — Retirement Lab":
    phase2_page()
elif page == "Phase 3 — Income & Tax":
    phase3_page()
elif page == "Phase 4 — Lifestyle":
    phase4_page()
elif page == "Phase 5 — My Plans":
    phase5_page()
elif page == "Reports":
    reports_page()
elif page == "AI Coach":
    ai_coach_page()
else:
    resources_page()
