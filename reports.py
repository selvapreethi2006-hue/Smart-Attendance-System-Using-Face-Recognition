"""Attendance percentage, monthly reports and exports."""
import io

import pandas as pd


def summary(persons, records, month=None):
    """One row per person. A working day is any day on which someone was marked.
    Days before a person registered are not counted against them."""
    if month:
        records = records[records["Date"].str.startswith(month)]
    working = sorted(records["Date"].unique())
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
