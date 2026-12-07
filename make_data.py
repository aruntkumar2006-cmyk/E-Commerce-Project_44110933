"""Creates the synthetic data/orders.csv (no personal data)."""
import csv
import random
from datetime import date, timedelta

random.seed(18)
CITIES = ["Chennai", "Bengaluru", "Hyderabad", "Mumbai", "Pune", "Delhi", "Kolkata", "Coimbatore"]
COURIERS = {"SwiftShip": .20, "BlueKite": .35, "ParcelPro": .50, "MetroDrop": .28, "ZoomCart": .42}
REASONS = ["heavy rain flooded route", "cyclone alert at hub", "truck breakdown on highway",
           "road blocked traffic jam", "festival sale volume spike", "sorting hub backlog",
           "item out of stock at warehouse", "packing delayed at warehouse",
           "wrong pincode on label", "customer phone unreachable", "rider shortage",
           "system glitch missed pickup", "reason not recorded"]


def row(number, ordered, promised, delivered, late):
    return [f"ORD{1000 + number}", random.choice(CITIES), random.choice(list(COURIERS)),
            ordered, promised, delivered, random.choice(REASONS) if late else ""]


rows = []
for n in range(1, 147):
    ordered = date(2026, 9, 1) + timedelta(days=random.randrange(80))
    promised = ordered + timedelta(days=random.randint(3, 7))
    item = row(n, ordered, promised, "", False)
    late = random.random() < COURIERS[item[2]]
    if late:
        item[6] = random.choice(REASONS)
        pending = random.random() < .15
        item[5] = "" if pending else promised + timedelta(days=random.randint(1, 8))
    else:
        item[5] = promised - timedelta(days=random.choice([0, 0, 1, 2]))
    rows.append(item)

# Undelivered orders that are not yet due
for n in range(147, 151):
    rows.append(row(n, date(2026, 12, 5), date(2026, 12, 28), "", False))

with open("data/orders.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["order_id", "city", "courier", "order_date",
                     "promised_date", "delivered_date", "delay_reason"])
    writer.writerows(rows)
