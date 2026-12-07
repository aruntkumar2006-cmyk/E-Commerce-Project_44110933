"""Pandas calculations and safety checks. No AI calls in this file."""
import re
from datetime import date

import pandas as pd

REQUIRED = ["order_id", "city", "courier", "order_date", "promised_date",
            "delivered_date", "delay_reason"]

BUCKETS = ["Weather", "Traffic or transport", "High order volume",
           "Warehouse or stock", "Address or contact issue",
           "Operational issue", "Other"]


def load_orders(source):
    """Read and validate a CSV. Returns (valid_rows, rejected_rows)."""
    try:
        df = pd.read_csv(source, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        raise ValueError("The file is empty.")
    except (pd.errors.ParserError, UnicodeDecodeError):
        raise ValueError("This file could not be read as a CSV.")

    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))
    if df.empty:
        raise ValueError("The file has column headings but no orders.")

    df = df[REQUIRED].apply(lambda col: col.str.strip())
    problems = pd.Series("", index=df.index)

    def flag(mask, text):
        problems[mask & (problems == "")] = text

    for col in ["order_id", "city", "courier"]:
        flag(df[col] == "", f"{col} is blank")
    flag(df["order_id"].duplicated(), "duplicate order_id")

    parsed = {}
    for col in ["order_date", "promised_date", "delivered_date"]:
        parsed[col] = pd.to_datetime(df[col], format="%Y-%m-%d", errors="coerce")
        bad = parsed[col].isna()
        if col == "delivered_date":
            bad &= df[col] != ""  # blank means not delivered yet
        flag(bad, f"{col} must be YYYY-MM-DD")

    flag(parsed["promised_date"] < parsed["order_date"], "promised before ordered")
    flag(parsed["delivered_date"] < parsed["order_date"], "delivered before ordered")
    flag(parsed["delivered_date"] > pd.Timestamp(date.today()),
         "delivered_date is in the future")

    for col, values in parsed.items():
        df[col] = values

    rejected = df[problems != ""].assign(problem=problems[problems != ""])
    valid = df[problems == ""].reset_index(drop=True)
    if valid.empty:
        raise ValueError("No valid rows. First problem: " + rejected["problem"].iloc[0])
    return valid, rejected


def add_delays(df, as_of):
    """delay_days = actual date (or as_of if undelivered) - promised, never below 0."""
    out = df.copy()
    end = out["delivered_date"].fillna(pd.Timestamp(as_of))
    out["delay_days"] = (end - out["promised_date"]).dt.days.clip(lower=0).astype(int)
    out["is_delayed"] = out["delay_days"] > 0
    out["status"] = out["delivered_date"].notna().map(
        {True: "Delivered", False: "Not delivered"})
    return out


def delay_stats(df, group):
    stats = df.groupby(group).agg(
        orders=("order_id", "count"),
        delayed=("is_delayed", "sum"),
    )
    stats["delay_rate_pct"] = (stats["delayed"] / stats["orders"] * 100).round(1)
    late = df[df["is_delayed"]].groupby(group)["delay_days"].mean().round(1)
    stats["avg_delay_days"] = late.reindex(stats.index).fillna(0)
    return stats.sort_values(["delay_rate_pct", "delayed"], ascending=False).reset_index()


# ---------- Customer message safety ----------

_DATE_PATTERNS = [
    r"\b\d{1,4}[-/.]\d{1,2}(?:[-/.]\d{1,4})?\b",
    r"\b\d{1,2}(?:st|nd|rd|th)\b",
    r"\b(?:january|february|march|april|june|july|august|september|october|november|december)\b",
    r"\b(?:jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b\.?\s*\d",
    r"\b\d{1,2}\s+(?:of\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\b",
    r"\bmay\s+\d",
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend)\b",
    r"\b(?:today|tonight|tomorrow|yesterday)\b",
    r"\b(?:next|this|coming)\s+(?:week|month|few\s+days)\b",
    r"\b(?:\d+|one|two|three|four|five|six|seven|few|couple\s+of)"
    r"(?:\s*(?:-|to)\s*\d+)?\s+(?:business\s+|working\s+)?(?:hours?|days?|weeks?)\b",
]

_GENERIC = {"express", "logistics", "courier", "couriers", "post", "india", "delivery",
            "services", "the", "road", "blue", "metro", "fast", "speed"}

_BANNED_PHRASES = ["courier", "carrier", "delivery partner", "logistics partner",
                   "shipping partner", "third party", "third-party",
                   "not our fault", "beyond our control", "out of our control"]


def _squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def check_message(message, couriers, internal_note=""):
    """Return a list of rule violations. An empty list means the message is safe."""
    problems = []
    text = (message or "").strip()
    if not text:
        return ["empty message"]
    lower = text.lower()

    words = len(text.split())
    if words > 60:
        problems.append(f"too long ({words} words)")
    if not re.search(r"sorry|apologi|apology|apologies", lower):
        problems.append("no apology")
    if any(re.search(p, lower) for p in _DATE_PATTERNS):
        problems.append("contains a date or delivery timeframe")

    squashed = _squash(text)
    for courier in couriers:
        name = _squash(str(courier))
        first = str(courier).split()[0].lower() if str(courier).split() else ""
        found = bool(name) and name in squashed
        if len(first) > 2 and first not in _GENERIC:
            found = found or bool(re.search(rf"\b{re.escape(first)}\b", lower))
        spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(courier)).lower()
        found = found or spaced in lower
        if found:
            problems.append("names a courier")
            break

    if any(p in lower for p in _BANNED_PHRASES):
        problems.append("shifts blame")

    note = re.findall(r"[a-z0-9]+", str(internal_note).lower())
    plain = " " + " ".join(re.findall(r"[a-z0-9]+", lower)) + " "
    size = min(4, len(note))
    if size >= 2 and any(" " + " ".join(note[i:i + size]) + " " in plain
                         for i in range(len(note) - size + 1)):
        problems.append("copies the internal note")
    return problems


def fallback_message(status):
    if status == "Delivered":
        return ("We are sorry your order reached you later than promised. "
                "Thank you for your patience, and please contact our support team "
                "if anything is not right.")
    return ("We are sorry your order is delayed. We are working to get it to you "
            "and appreciate your patience. Please contact our support team if you "
            "need help.")


# ---------- How to reduce delays (fixed rules, no AI) ----------

BUCKET_ACTIONS = {
    "Weather": "Watch weather alerts, plan backup routes and add buffer days in bad seasons.",
    "Traffic or transport": "Use alternate routes, check vehicles regularly and keep a backup vehicle.",
    "High order volume": "Forecast sale demand early and add temporary staff and capacity.",
    "Warehouse or stock": "Keep safety stock and track packing and dispatch time daily.",
    "Address or contact issue": "Verify pincode and phone number when the order is placed.",
    "Operational issue": "Plan rider backup and set alerts for missed pickups.",
    "Other": "Make staff record a clear delay reason so it can be fixed.",
}


def reduction_tips(orders, courier_stats, city_stats):
    """Priority actions built from the pandas results."""
    if not orders["is_delayed"].any():
        return []
    courier, city = courier_stats.iloc[0], city_stats.iloc[0]
    tips = [
        f"**Courier:** {courier['courier']} has the highest delay rate "
        f"({courier['delay_rate_pct']}% of {courier['orders']} orders). Review its "
        "performance and move some orders to a better courier.",
        f"**City:** {city['city']} has the highest delay rate "
        f"({city['delay_rate_pct']}% of {city['orders']} orders). Check its hub "
        "capacity and allow more realistic promised dates.",
    ]
    overdue = int((orders["is_delayed"] & orders["delivered_date"].isna()).sum())
    if overdue:
        tips.append(f"**Urgent:** {overdue} overdue order(s) are still not delivered. "
                    "Follow up on these first, oldest first.")
    return tips


def reason_actions(delayed):
    """One action per delay bucket, most frequent bucket first."""
    table = delayed["reason_bucket"].value_counts().rename_axis("reason_bucket")
    table = table.reset_index(name="delayed_orders")
    table["action"] = table["reason_bucket"].map(BUCKET_ACTIONS)
    return table
