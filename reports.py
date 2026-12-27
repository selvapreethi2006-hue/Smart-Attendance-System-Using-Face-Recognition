"""Attendance percentage, monthly reports and exports."""
import io
from datetime import date

import pandas as pd
from fpdf import FPDF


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


def to_pdf(title, table):
    """A printable table. Characters outside Latin-1 are shown as '?'."""
    def clean(value):
        return str(value).encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF(orientation="L")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    with pdf.table() as grid:
        for values in [list(table.columns)] + table.astype(str).values.tolist():
            row = grid.row()
            for value in values:
                row.cell(clean(value))
    return bytes(pdf.output())


def to_excel(sheets):
    """Turn {sheet name: DataFrame} into .xlsx bytes."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for title, df in sheets.items():
            df.to_excel(writer, sheet_name=title, index=False)
    return buffer.getvalue()
