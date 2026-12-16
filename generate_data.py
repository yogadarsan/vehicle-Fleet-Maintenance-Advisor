import os
import random

import pandas as pd

random.seed(39)
TODAY = pd.Timestamp("2026-12-16")
BASE_COST = {"Bus": 8000, "Van": 4500, "Car": 2500}
SERVICES = ["Oil change", "Brake", "Tyre", "General"]
rows = []


def add(vid, vtype, date, odo, current, service, cost):
    rows.append(dict(vehicle_id=vid, vehicle_type=vtype, service_date=date, odometer_km=odo,
                     current_km=current, service_type=service, cost=cost))


for i in range(38):
    vid, vtype = f"V{i + 1:03d}", random.choice(list(BASE_COST))
    group = i % 3   # 0 = not due, 1 = due, 2 = overdue
    if group == 0:
        days, km = random.randint(10, 150), random.randint(500, 9000)
    elif random.random() < 0.5:     # triggered by time
        days = random.randint(180, 209) if group == 1 else random.randint(210, 300)
        km = random.randint(3000, 9000)
    else:                           # triggered by distance
        days = random.randint(60, 170)
        km = random.randint(10000, 10900) if group == 1 else random.randint(11000, 14000)
    current = random.randint(60000, 150000)
    date, odo = TODAY - pd.Timedelta(days=days), current - km
    for _ in range(4):              # latest record first, then older ones
        add(vid, vtype, date.strftime("%Y-%m-%d"), odo, current, random.choice(SERVICES),
            BASE_COST[vtype] + random.randint(-1000, 3000))
        date -= pd.Timedelta(days=random.randint(60, 120))
        odo -= random.randint(4000, 7000)

add("V039", "Van", "", "", 42000, "", "")                          # no service history
add("V040", "Car", "2026-09-01", 55000, 52000, "General", 2800)    # current_km too low

os.makedirs("data", exist_ok=True)
pd.DataFrame(rows).to_csv("data/fleet_service.csv", index=False)
print(f"Created {len(rows)} rows")
