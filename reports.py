"""Attendance percentage, monthly reports and exports."""
import io
from datetime import date

import pandas as pd


def summary(persons, records, month=None, calendar=None):
    """One row per person. A working day is a past or current Class day, or any day
    on which someone was marked. Holidays never count. Days before a person
    registered are not counted against them."""
    calendar = calendar or {}
    holidays = {d for d, kind in calendar.items() if kind == "Holiday"}
    today = date.today().isoformat()
    classes = {d for d, kind in calendar.items() if kind == "Class" and d <= today}
    records = records[~records["Date"].isin(holidays)]
    if month:
        records = records[records["Date"].str.startswith(month)]
        classes = {d for d in classes if d.startswith(month)}
    working = set(records["Date"]) | classes
    rows = []
    for p in persons:
        present = set(records.loc[records["Name"] == p["name"], "Date"])
        eligible = {d for d in working if d >= p["registered_on"]} | present
        pct = round(100 * len(present) / len(eligible), 1) if eligible else 0.0
        late = ((records["Name"] == p["name"]) & (records["Status"] == "Late")).sum()
        rows.append({"Name": p["name"], "Present": len(present), "Late": int(late),
                     "Absent": len(eligible) - len(present),
                     "Working Days": len(eligible), "Attendance %": pct})
    return pd.DataFrame(rows, columns=["Name", "Present", "Late", "Absent", "Working Days", "Attendance %"])


def to_excel(sheets):
    """Turn {sheet name: DataFrame} into .xlsx bytes."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for title, df in sheets.items():
            df.to_excel(writer, sheet_name=title, index=False)
    return buffer.getvalue()
