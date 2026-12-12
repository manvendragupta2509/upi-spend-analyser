import io
import re
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="UPI Spending Analyser", page_icon="💸", layout="wide")

SAMPLE = """Date,Merchant,Amount
2026-10-03,Netflix,199
2026-10-05,Swiggy,340
2026-10-12,Uber,180
2026-10-21,Flipkart,650
2026-11-03,Netflix,199
2026-11-09,Zomato,420
2026-11-15,Amazon,899
2026-11-22,Ola,150
2026-12-03,Netflix,199
2026-12-07,Swiggy,260
2026-12-09,Chai Point,60
"""

RULES = {"Food": ["swiggy", "zomato", "chai"], "Travel": ["uber", "ola"],
         "Shopping": ["amazon", "flipkart"], "Entertainment": ["netflix", "spotify"]}
COLOURS = {"Food": "#E4572E", "Travel": "#17A398", "Shopping": "#7B5EA7",
           "Entertainment": "#F2A541", "Other": "#6C7A89"}

def categorise(name):
    for category, words in RULES.items():
        if any(w in re.findall(r"[a-z]+", str(name).lower()) for w in words):
            return category
    return "Other"

st.markdown("""<style>
.hero {background: linear-gradient(120deg,#123C69,#17A398); color:white;
       padding:28px 32px; border-radius:18px; margin-bottom:18px;}
.hero h1 {color:white; margin:0; padding:0;}
</style>
<div class="hero"><h1>💸 Where did my money go?</h1>
<p>Upload your spending, set a budget and explore.</p></div>""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Controls")
    file = st.file_uploader("CSV with Date, Merchant, Amount", type="csv")
    budget = st.slider("Monthly budget (₹)", 500, 20000, 1500, step=100)

try:
    df = pd.read_csv(file or io.StringIO(SAMPLE))
    df = df[["Date", "Merchant", "Amount"]]
    df["Date"] = pd.to_datetime(df["Date"])
    df["Amount"] = pd.to_numeric(df["Amount"])
    df = df.dropna()
except (KeyError, ValueError):
    st.error("Your CSV needs columns named Date, Merchant and Amount, with valid values.")
    st.stop()

if df.empty:
    st.warning("This file has no transactions.")
    st.stop()

df["Category"] = df["Merchant"].apply(categorise)
df["Month"] = df["Date"].dt.strftime("%Y-%m")

with st.sidebar:
    month = st.selectbox("Month", ["All months"] + sorted(df["Month"].unique(), reverse=True))
    chosen = st.multiselect("Categories", list(COLOURS), default=list(COLOURS))

overview, subs, data = st.tabs(["📊 Overview", "🔁 Subscriptions", "✏️ Transactions"])

# Built first so that category edits update the charts
with data:
    st.caption("Wrong category? Click it and pick another one.")
    df = st.data_editor(
        df, hide_index=True, key=f"editor-{file.name if file else 'sample'}",
        disabled=["Date", "Merchant", "Amount", "Month"],
        column_config={
            "Category": st.column_config.SelectboxColumn(options=list(COLOURS), required=True),
            "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
            "Amount": st.column_config.NumberColumn(format="₹%d")})
    st.download_button("Download as CSV", df.to_csv(index=False), "spending.csv")

view = df[df["Category"].isin(chosen)]
if month != "All months":
    view = view[view["Month"] == month]

with overview:
    if view.empty:
        st.info("Nothing to show. Pick another month or add a category.")
    else:
        total = view["Amount"].sum()
        limit = budget * view["Month"].nunique()
        top = view.groupby("Category")["Amount"].sum().idxmax()

        a, b, c = st.columns(3)
        a.metric("Total spent", f"₹{total:,.0f}")
        b.metric("Payments", len(view))
        c.metric("Biggest category", top)

        used = total / limit
        st.progress(min(used, 1.0), text=f"{used:.0%} of your ₹{limit:,.0f} budget used")
        if used > 1:
            st.error(f"Over budget by ₹{total - limit:,.0f}")
        else:
            st.success(f"₹{limit - total:,.0f} left")

        left, right = st.columns(2)
        left.plotly_chart(px.pie(view, values="Amount", names="Category", hole=0.55,
                                 color="Category", color_discrete_map=COLOURS,
                                 title="By category"))
        right.plotly_chart(px.bar(view, x="Date", y="Amount", color="Category",
                                  color_discrete_map=COLOURS, hover_data=["Merchant"],
                                  title="Over time"))

with subs:
    repeat = df.groupby(["Merchant", "Amount"])["Month"].nunique()
    repeat = repeat[repeat >= 2].reset_index(name="Months seen")
    if repeat.empty:
        st.info("No repeating payments found yet.")
    for row in repeat.itertuples():
        st.metric(row.Merchant, f"₹{row.Amount:,.0f} a month",
                  f"₹{row.Amount * 12:,.0f} a year", delta_color="off")