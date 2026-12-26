"""Attendance anomalies and forecasts. Simple statistical rules, not a trained model."""
import math
from datetime import date

import pandas as pd


def _history(person, records, calendar):
    """(finished working days, days present, the person's own rows without holidays)."""
    holidays = {d for d, kind in calendar.items() if kind == "Holiday"}
    today = date.today().isoformat()
    records = records[~records["Date"].isin(holidays)]
    classes = {d for d, kind in calendar.items() if kind == "Class" and d <= today}
    mine = records[records["Name"] == person["name"]].sort_values("Date")
    present = set(mine["Date"])
    working = (set(records["Date"]) | classes) - {today}
    days = sorted({d for d in working if d >= person["registered_on"]} | present)
    return days, present, mine


def _minutes(text):
    hours, minutes = text.split(":")[:2]
    return int(hours) * 60 + int(minutes)


def anomalies(persons, records, calendar):
    found = []

    def add(person, what, detail):
        found.append({"Name": person["name"], "Anomaly": what, "Detail": detail})

    for person in persons:
        days, present, mine = _history(person, records, calendar)

        missed = 0
        for day in reversed(days):
            if day in present:
                break
            missed += 1
        if missed >= 3:
            add(person, "Absent in a row", f"Last {missed} working days")

        if len(days) >= 10:
            recent = sum(d in present for d in days[-5:]) / 5
            before = sum(d in present for d in days[:-5]) / len(days[:-5])
            if before - recent >= 0.4:
                add(person, "Sudden drop", f"{before:.0%} earlier, {recent:.0%} in the last 5 days")

        timed = mine[mine["Status"] != "Manual"]
        if len(timed) >= 6:
            usual = timed["Time"].iloc[:-1].map(_minutes).median()
            last = timed.iloc[-1]
            if abs(_minutes(last["Time"]) - usual) >= 90:
                add(person, "Unusual arrival time",
                    f"{last['Date']} at {last['Time'][:5]}, usually about "
                    f"{int(usual) // 60:02d}:{int(usual) % 60:02d}")

        past = timed[timed["Date"] < date.today().isoformat()]
        if len(past) >= 4:
            earlier, last = past.iloc[:-1], past.iloc[-1]
            if (earlier["Check Out"] != "").mean() >= 0.75 and last["Check Out"] == "":
                add(person, "Missing check-out", last["Date"])

        manual = (mine["Status"].tail(10) == "Manual").sum()
        if manual >= 3:
            add(person, "Many manual entries", f"{manual} of the last 10 entries")
    return pd.DataFrame(found, columns=["Name", "Anomaly", "Detail"])


def forecast(persons, records, calendar, limit=75):
    """Estimate each person's percentage after the remaining Class days in the calendar."""
    today = date.today().isoformat()
    remaining = sum(kind == "Class" and d > today for d, kind in calendar.items())
    rows = []
    for person in persons:
        days, present, _ = _history(person, records, calendar)
        if not days:
            continue
        attended = sum(d in present for d in days)
        overall = attended / len(days)
        recent = sum(d in present for d in days[-10:]) / len(days[-10:])
        rate = (overall + recent) / 2  # recent behaviour counts for more
        total = len(days) + remaining
        needed = max(0, math.ceil(limit * total / 100 - 1e-9) - attended)
        if remaining == 0:
            advice = "No future class days set"
        elif needed == 0:
            advice = "Already safe"
        elif needed > remaining:
            advice = "Cannot reach the limit"
        else:
            advice = f"Attend {needed} of the next {remaining}"
        rows.append({"Name": person["name"], "Current %": round(100 * overall, 1),
                     "Predicted %": round(100 * (attended + rate * remaining) / total, 1),
                     "To reach the limit": advice})
    return pd.DataFrame(rows, columns=["Name", "Current %", "Predicted %", "To reach the limit"])
