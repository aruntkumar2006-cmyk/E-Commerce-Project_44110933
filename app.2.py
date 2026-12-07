"""E-commerce Order Delay Explainer (Streamlit + Groq + pandas)."""
import hashlib
import io
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import ai
from logic import (add_delays, delay_stats, load_orders, reason_actions,
                   reduction_tips)

load_dotenv()
SAMPLE = Path(__file__).parent / "data" / "orders.csv"


def get_api_key():
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:  # no secrets.toml when running locally
        pass
    return os.getenv("GROQ_API_KEY")


def ai_error(error):
    st.error(f"AI request failed ({type(error).__name__}). Check the API key, "
             "model name and rate limit, then try again.")


st.set_page_config(page_title="Order Delay Explainer", layout="wide")
st.title("E-commerce Order Delay Explainer")
st.caption("Upload orders, find delays, and draft safe customer updates.")

# ----- Upload -----
upload = st.file_uploader("Upload orders CSV", type=["csv"])
use_sample = st.checkbox("Use the sample data", value=False)
as_of = st.date_input("Count undelivered orders as of", value=date.today())

if upload is not None:
    raw = upload.getvalue()
elif use_sample:
    raw = SAMPLE.read_bytes()
else:
    st.info("Upload a CSV or tick 'Use the sample data' to begin.")
    st.stop()

try:
    valid, rejected = load_orders(io.BytesIO(raw))
except ValueError as error:
    st.error(str(error))
    st.stop()

# Clear old AI results when the data or date changes
signature = hashlib.sha256(raw).hexdigest() + str(as_of)
if st.session_state.get("signature") != signature:
    for key in ["summary", "buckets", "failed"]:
        st.session_state.pop(key, None)
    st.session_state["signature"] = signature
    st.session_state["messages"] = {}

orders = add_delays(valid, as_of)
delayed = orders[orders["is_delayed"]].sort_values("delay_days", ascending=False)

if not rejected.empty:
    st.warning(f"{len(rejected)} row(s) were skipped because of data problems.")
    with st.expander("Show skipped rows"):
        st.dataframe(rejected)
with st.expander("Preview data"):
    st.dataframe(orders)

# ----- Dashboard -----
st.header("Delay dashboard")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Orders", len(orders))
c2.metric("Delayed", len(delayed))
c3.metric("Delay rate", f"{len(delayed) / len(orders):.1%}")
c4.metric("Avg delay (days)", f"{delayed['delay_days'].mean():.1f}" if len(delayed) else "0")

courier_stats = delay_stats(orders, "courier")
city_stats = delay_stats(orders, "city")
left, right = st.columns(2)
for column, label, stats in [(left, "courier", courier_stats), (right, "city", city_stats)]:
    column.subheader(f"By {label}")
    column.bar_chart(stats.set_index(label)["delay_rate_pct"], y_label="Delay rate %")
    column.dataframe(stats, hide_index=True)

# ----- How to reduce delays -----
reduce_box = st.container()  # reason-wise actions are added after classification
if not delayed.empty:
    reduce_box.header("How to reduce delays")
    for tip in reduction_tips(orders, courier_stats, city_stats):
        reduce_box.markdown("- " + tip)

if delayed.empty:
    st.success("No delayed orders found, so there are no messages to write.")
    st.stop()

# ----- AI features -----
api_key = get_api_key()
if not api_key:
    st.warning("Add GROQ_API_KEY to .env or Streamlit Secrets to use the AI features.")
    st.stop()
client = ai.make_client(api_key)

st.header("AI insights")
if st.button("Summarise worst couriers and cities"):
    try:
        with st.spinner("Writing summary..."):
            st.session_state["summary"] = ai.summarise(client, courier_stats, city_stats)
    except Exception as error:
        ai_error(error)
if "summary" in st.session_state:
    st.write(st.session_state["summary"])

st.header("Delay reason buckets")
if st.button("Classify delay reasons"):
    try:
        with st.spinner("Classifying..."):
            mapping, failed = ai.classify_reasons(client, delayed["delay_reason"])
        st.session_state["buckets"] = mapping
        st.session_state["failed"] = failed
        st.session_state["messages"] = {}
    except Exception as error:
        ai_error(error)

if "buckets" not in st.session_state:
    reduce_box.caption("Click 'Classify delay reasons' below to see actions for each reason.")
    st.info("Classify the delay reasons first, then generate messages.")
    st.stop()

mapping = st.session_state["buckets"]
if st.session_state["failed"]:
    st.warning(f"{st.session_state['failed']} note(s) got invalid AI output "
               "and were placed in 'Other'.")
delayed = delayed.assign(reason_bucket=delayed["delay_reason"].map(mapping).fillna("Other"))
reduce_box.subheader("Actions by delay reason")
reduce_box.table(reason_actions(delayed).set_index("reason_bucket"))
with st.expander("Classification JSON"):
    st.json({note: bucket for note, bucket in mapping.items() if note})

# ----- Messages -----
st.header("Customer messages")
messages = st.session_state["messages"]
pending = delayed[~delayed["order_id"].isin(messages)]
st.write(f"{len(messages)} of {len(delayed)} delayed orders have a message.")

if not pending.empty:
    count = st.number_input("How many to generate now", 1, len(pending),
                            min(10, len(pending)))
    if st.button("Generate messages"):
        bar = st.progress(0.0)
        couriers = orders["courier"].unique().tolist()
        try:
            for n, row in enumerate(pending.head(int(count)).itertuples(), 1):
                messages[row.order_id] = ai.write_message(
                    client, row.status, row.reason_bucket, couriers, row.delay_reason)
                bar.progress(n / int(count))
        except Exception as error:
            ai_error(error)  # messages already written are kept
        else:
            st.rerun()

if messages:
    results = delayed[delayed["order_id"].isin(messages)][
        ["order_id", "city", "status", "delay_days", "reason_bucket"]].copy()
    for field in ["message", "source", "attempts", "rejected"]:
        results[field] = results["order_id"].map(lambda o: messages[o][field])

    chosen = st.selectbox("Preview an order", results["order_id"])
    st.info(messages[chosen]["message"])
    st.caption(f"Source: {messages[chosen]['source']} | "
               f"Attempts: {messages[chosen]['attempts']}")
    st.dataframe(results, hide_index=True)

    export = results[["order_id", "city", "message"]]
    st.download_button("Export messages (CSV)", export.to_csv(index=False),
                       "delay_messages.csv", "text/csv")
