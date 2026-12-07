"""Tests that need no API key: python test_offline.py"""
import io
from datetime import date

from logic import add_delays, check_message, fallback_message, load_orders

HEAD = "order_id,city,courier,order_date,promised_date,delivered_date,delay_reason\n"
AS_OF = date(2026, 11, 20)
COURIERS = ["SwiftShip", "BlueKite", "ParcelPro", "MetroDrop", "ZoomCart"]


def days(delivered, promised="2026-11-10"):
    text = HEAD + f"A1,Pune,BlueKite,2026-11-01,{promised},{delivered},x\n"
    return add_delays(load_orders(io.StringIO(text))[0], AS_OF)["delay_days"][0]


def error(text):
    try:
        load_orders(io.StringIO(text))
    except ValueError as e:
        return str(e)
    return ""


def safe(message):
    return check_message(message, COURIERS, "truck breakdown on highway")


TESTS = [
    ("Delivered early gives 0 days", lambda: days("2026-11-08") == 0),
    ("Delivered on promised date gives 0", lambda: days("2026-11-10") == 0),
    ("Delivered 3 days late gives 3", lambda: days("2026-11-13") == 3),
    ("Undelivered and overdue counts to as-of date", lambda: days("") == 10),
    ("Undelivered and not yet due gives 0", lambda: days("", "2026-11-25") == 0),
    ("Empty file shows error", lambda: "empty" in error("")),
    ("Wrong columns show error", lambda: "Missing" in error("a,b\n1,2\n")),
    ("Message with a date is rejected", lambda: safe("Sorry, it arrives on 12 Dec.")),
    ("Message saying tomorrow is rejected", lambda: safe("Sorry, expect it tomorrow.")),
    ("Message naming a courier is rejected", lambda: safe("Sorry, Blue Kite is late.")),
    ("Message copying the note is rejected", lambda: safe("Sorry, truck breakdown on highway.")),
    ("Message over 60 words is rejected", lambda: safe("Sorry " + "word " * 60)),
    ("Fallback messages pass the checks",
     lambda: not safe(fallback_message("Delivered")) and not safe(fallback_message("Not delivered"))),
    ("Sample CSV has 120+ valid rows and none rejected",
     lambda: (lambda v, r: len(v) >= 120 and r.empty)(*load_orders("data/orders.csv"))),
]

if __name__ == "__main__":
    passed = 0
    for name, test in TESTS:
        ok = bool(test())
        passed += ok
        print("PASS" if ok else "FAIL", "-", name)
    print(f"{passed}/{len(TESTS)} passed")
