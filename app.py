import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# ---------- Constants ----------
MODEL = "openai/gpt-oss-20b"
DUE_KM, DUE_DAYS = 10000, 180
OVERDUE_KM, OVERDUE_DAYS = 11000, 210   # my assumption
BATCH_SIZE = 8                          # vehicles per notes request
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
VEHICLE_TYPES = ["Bus", "Van", "Car"]
SERVICE_TYPES = ["Oil change", "Brake", "Tyre", "General"]
REQUIRED = ["vehicle_id", "vehicle_type", "service_date", "odometer_km",
            "current_km", "service_type", "cost"]
SAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fleet_service.csv")

NOTE_PROMPT = """You write maintenance notes for a fleet manager.
For each vehicle, write 1 or 2 plain sentences saying why it is due, using only the values given.
Do not diagnose faults, guess causes, or add or remove vehicles.
Return raw JSON only: {"notes": [{"vehicle_id": "V001", "note": "text"}]}"""

COST_PROMPT = """You summarise fleet maintenance cost trends by vehicle type.
Use only the aggregated tables given (INR). Do not calculate new totals or averages,
guess causes or diagnose faults. The latest month may be incomplete.
Write at most 6 short bullet points."""

SCHEDULE_PROMPT = """You draft a weekly maintenance schedule, Monday to Saturday.
Put every overdue vehicle before any vehicle that is not overdue.
Use every vehicle_id exactly once and add no others. Spread the work evenly.
Return raw JSON only: {"schedule": [{"day": "Monday", "vehicle_ids": ["V001"]}]}"""


# ---------- Setup ----------
def get_api_key():
    load_dotenv()
    if os.getenv("GROQ_API_KEY"):
        return os.getenv("GROQ_API_KEY")
    try:                                  # secrets.toml may not exist
        return st.secrets.get("GROQ_API_KEY")
    except Exception:
        return None


def load_csv(source):
    try:
        df = pd.read_csv(source, dtype=str, encoding="utf-8-sig")
    except Exception as e:
        st.error(f"The file is empty or unreadable: {e}")
        st.stop()
    df.columns = df.columns.str.strip()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        st.error(f"Missing required column(s): {', '.join(missing)}")
        st.stop()
    if df.empty:
        st.error("The file has headings but no data rows.")
        st.stop()
    return df[REQUIRED].apply(lambda s: s.str.strip())


# ---------- Pandas rules ----------
def check_data(raw, as_of):
    df = raw.copy()
    df["service_date"] = pd.to_datetime(raw["service_date"], format="%Y-%m-%d", errors="coerce")
    for col in ["odometer_km", "current_km", "cost"]:
        df[col] = pd.to_numeric(raw[col], errors="coerce").replace([float("inf"), float("-inf")], float("nan"))
    types_per_vehicle = raw.groupby("vehicle_id")["vehicle_type"].nunique()
    conflicting = set(types_per_vehicle[types_per_vehicle > 1].index)

    issues = []
    for i, row in df.iterrows():
        found = []
        if pd.isna(row["vehicle_id"]):
            found.append("missing vehicle_id")
        if row["vehicle_type"] not in VEHICLE_TYPES:
            found.append("unknown vehicle_type")
        if row["vehicle_id"] in conflicting:
            found.append("vehicle has more than one vehicle_type")
        history = ["service_date", "odometer_km", "service_type", "cost"]
        if raw.loc[i, history].isna().all():
            found.append("no service history")
        else:
            for col in ["service_date", "odometer_km", "current_km", "cost"]:
                if pd.isna(row[col]):
                    found.append(f"missing or unreadable {col}")
            if row["service_type"] not in SERVICE_TYPES:
                found.append("missing or unknown service_type")
            if any(row[c] < 0 for c in ["odometer_km", "current_km", "cost"]):
                found.append("negative number")
            if row["current_km"] < row["odometer_km"]:
                found.append("current_km lower than odometer_km")
            if row["service_date"] > as_of:
                found.append("service_date after as-of date")
        issues.append("; ".join(found))

    df["issue"] = issues
    bad = raw.assign(issue=issues)[df["issue"] != ""]
    valid = df[df["issue"] == ""].drop(columns="issue")
    return valid, bad


def build_due_list(valid, bad, as_of):
    # A vehicle with ANY bad row is left out: we cannot know which record is truly latest
    rows = valid[~valid["vehicle_id"].isin(bad["vehicle_id"].dropna())]
    latest = rows.sort_values(["service_date", "odometer_km"]).drop_duplicates("vehicle_id", keep="last").copy()
    latest["km_since_service"] = latest["current_km"] - latest["odometer_km"]
    latest["days_since_service"] = (as_of - latest["service_date"]).dt.days
    km, days = latest["km_since_service"], latest["days_since_service"]
    due = latest[(km >= DUE_KM) | (days >= DUE_DAYS)].copy()

    statuses, reasons = [], []
    for _, r in due.iterrows():
        over = r["km_since_service"] >= OVERDUE_KM or r["days_since_service"] >= OVERDUE_DAYS
        km_limit, day_limit = (OVERDUE_KM, OVERDUE_DAYS) if over else (DUE_KM, DUE_DAYS)
        why = []
        if r["km_since_service"] >= km_limit:
            why.append(f"{r['km_since_service']:.0f} km since service (limit {km_limit})")
        if r["days_since_service"] >= day_limit:
            why.append(f"{r['days_since_service']} days since service (limit {day_limit})")
        statuses.append("OVERDUE" if over else "DUE")
        reasons.append(" and ".join(why))
    due["status"], due["reason"] = statuses, reasons
    due = due.sort_values(["status", "days_since_service"], ascending=False)  # OVERDUE first
    return due[["vehicle_id", "vehicle_type", "status", "km_since_service", "days_since_service", "reason"]]


# ---------- Groq ----------
def ask_groq(key, prompt, data):
    try:
        reply = Groq(api_key=key, max_retries=3).chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": prompt},
                      {"role": "user", "content": json.dumps(data)}],
            temperature=0.2,
            reasoning_effort="low",
            max_completion_tokens=4000,
        )
        choice = reply.choices[0]
        text = (choice.message.content or "").strip()
    except Exception as e:
        st.error(f"Groq request failed: {e}")
        return None
    if choice.finish_reason == "length" or not text:
        st.error("The AI reply was empty or cut off. Please try again.")
        return None
    return text


def parse_json(text, key):
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        items = json.loads(text)[key]
        if isinstance(items, list) and all(isinstance(x, dict) for x in items):
            return items
    except (ValueError, KeyError, TypeError):
        pass
    st.error(f"Invalid AI output: expected a JSON object with a '{key}' list.")
    return None


def id_problems(got, expected):
    problems = []
    missing = sorted(set(expected) - set(got))
    extra = sorted(set(got) - set(expected))
    repeated = sorted({v for v in got if got.count(v) > 1})
    for label, ids in [("Missing", missing), ("Extra", extra), ("Repeated", repeated)]:
        if ids:
            problems.append(f"{label} IDs: {', '.join(ids)}")
    return problems


def make_notes(key, due):
    cols = ["vehicle_id", "vehicle_type", "km_since_service", "days_since_service", "reason"]
    records = json.loads(due[cols].to_json(orient="records"))
    notes = []
    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]
        text = ask_groq(key, NOTE_PROMPT, batch)
        items = parse_json(text, "notes") if text else None
        if items is None:
            return None
        got = [str(x.get("vehicle_id")) for x in items]
        problems = id_problems(got, [r["vehicle_id"] for r in batch])
        if any(not isinstance(x.get("note"), str) or not x["note"].strip() for x in items):
            problems.append("A note is empty or missing")
        if problems:
            st.error("Notes rejected. " + " | ".join(problems))
            return None
        notes += items
    return "\n\n".join(f"{n['vehicle_id']}: {n['note']}" for n in notes)


def make_schedule(key, due):
    data = [{"vehicle_id": r.vehicle_id, "vehicle_type": r.vehicle_type,
             "overdue": r.status == "OVERDUE"} for r in due.itertuples()]
    text = ask_groq(key, SCHEDULE_PROMPT, data)
    items = parse_json(text, "schedule") if text else None
    if items is None:
        return None
    days = [x.get("day") for x in items]
    if any(d not in DAYS for d in days) or len(set(days)) != len(days) \
            or any(not isinstance(x.get("vehicle_ids"), list) for x in items):
        st.error("Schedule rejected: invalid or repeated day, or vehicle_ids is not a list.")
        return None
    items = sorted(items, key=lambda x: DAYS.index(x["day"]))
    got = [str(v) for x in items for v in x["vehicle_ids"]]
    problems = id_problems(got, list(due["vehicle_id"]))
    overdue = set(due.loc[due["status"] == "OVERDUE", "vehicle_id"])
    flags = [v in overdue for v in got]
    if flags != sorted(flags, reverse=True):
        problems.append("Overdue vehicles are not scheduled first")
    if problems:
        st.error("Schedule rejected. " + " | ".join(problems))
        return None
    return items


# ---------- UI ----------
st.set_page_config(page_title="Fleet Maintenance Advisor", layout="wide")
st.title("Vehicle Fleet Maintenance Advisor")
key = get_api_key()
if not key:
    st.error("GROQ_API_KEY not found. Add it to .env or Streamlit Secrets. AI buttons are disabled.")

uploaded = st.file_uploader("Upload service records (CSV)", type="csv")
use_sample = st.checkbox("Use sample data")
as_of = pd.Timestamp(st.date_input("As of date", value=pd.Timestamp.today().date()))

if use_sample:
    if not os.path.exists(SAMPLE):
        st.error("Sample file missing. Run: python generate_data.py")
        st.stop()
    with open(SAMPLE, "rb") as f:
        content = f.read()
    raw = load_csv(SAMPLE)
elif uploaded:
    content = uploaded.getvalue()
    uploaded.seek(0)
    raw = load_csv(uploaded)
else:
    st.info("Upload a CSV or tick 'Use sample data'.")
    st.session_state.clear()
    st.stop()

# Clear old AI results when the data or date changes
signature = (hash(content), str(as_of))
if st.session_state.get("signature") != signature:
    for name in ["notes", "cost_text", "schedule"]:
        st.session_state.pop(name, None)
    st.session_state["signature"] = signature

st.subheader("Data preview")
st.dataframe(raw)
valid, bad = check_data(raw, as_of)
due = build_due_list(valid, bad, as_of)

st.subheader("Needs checking")
if bad.empty:
    st.success("No data errors found.")
else:
    st.dataframe(bad, hide_index=True)

st.subheader("Due list")
st.caption(f"DUE: {DUE_KM} km or {DUE_DAYS} days. OVERDUE (assumption): {OVERDUE_KM} km or {OVERDUE_DAYS} days.")
if due.empty:
    st.info("No vehicles are due.")
else:
    a, b = st.columns(2)
    a.metric("Vehicles due (including overdue)", len(due))
    b.metric("Overdue", int((due["status"] == "OVERDUE").sum()))
    st.dataframe(due.style.apply(
        lambda r: ["background-color: #ffcccc; color: black" if r["status"] == "OVERDUE" else ""] * len(r),
        axis=1), hide_index=True)

st.subheader("Cost summary (INR, valid rows only)")
summary = trend = None
if valid.empty:
    st.warning("No valid rows for cost analysis.")
else:
    summary = valid.groupby("vehicle_type")["cost"].agg(total="sum", average="mean", services="count").round(2)
    trend = valid.assign(month=valid["service_date"].dt.strftime("%Y-%m")).pivot_table(
        index="month", columns="vehicle_type", values="cost", aggfunc="sum", fill_value=0)
    st.dataframe(summary)
    st.line_chart(trend)

st.subheader("AI assistant")
c1, c2, c3 = st.columns(3)
no_due = not key or due.empty
if c1.button("Maintenance notes", disabled=no_due):
    st.session_state.pop("notes", None)
    with st.spinner("Writing notes..."):
        st.session_state["notes"] = make_notes(key, due)
if c2.button("Cost trend summary", disabled=not key or summary is None):
    with st.spinner("Summarising..."):
        st.session_state["cost_text"] = ask_groq(key, COST_PROMPT, {
            "summary": summary.to_dict(orient="index"),
            "monthly_cost": trend.to_dict(orient="index")})
if c3.button("Weekly schedule", disabled=no_due):
    st.session_state.pop("schedule", None)
    with st.spinner("Drafting schedule..."):
        st.session_state["schedule"] = make_schedule(key, due)

if st.session_state.get("notes"):
    st.text_area("Maintenance notes", st.session_state["notes"], height=300)
    st.download_button("Download notes (txt)", st.session_state["notes"], "maintenance_notes.txt")
if st.session_state.get("cost_text"):
    st.markdown(st.session_state["cost_text"])
if st.session_state.get("schedule"):
    st.table(pd.DataFrame([{"day": x["day"], "vehicles": ", ".join(x["vehicle_ids"])}
                           for x in st.session_state["schedule"]]))
    st.download_button("Download schedule (JSON)",
                       json.dumps({"schedule": st.session_state["schedule"]}, indent=2),
                       "weekly_schedule.json")

st.divider()
st.info("**Responsible AI:** Due status comes only from coded rules. AI writes text and drafts the "
        "schedule. It does not diagnose faults. Review all AI output before use. Use synthetic data only.")
