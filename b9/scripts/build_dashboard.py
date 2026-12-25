#!/usr/bin/env python3
"""
B9 Dashboard builder.

Reads the site work-schedule (the "database" Google Sheet: one tab per workstream)
and writes the B9 Dashboard Excel in the fixed company format
(assets/dashboard_template.xlsx).

Input (pick one):
  --fetch URL        download the Google Sheet as Excel (sheet must be viewable by link)
  --xlsx FILE        an Excel download of the sheet (File > Download > .xlsx)
  --input FILE.json  {"title": "...", "url": "...", "tabs": {"CIVIL": [[cell, ...], ...], ...}}
                     cells exactly as shown in Google Sheets (formatted text)

Other options:
  --output FILE.xlsx     where to write the dashboard (required unless --self-test)
  --previous FILE.xlsx   an earlier B9 dashboard, to list what changed
  --html FILE.html       also write the interactive HTML dashboard (KPIs, charts, filters)
  --today YYYY-MM-DD     date used for "Overdue" (default: today)
  --self-test            build from a built-in sample and check the result

Only this script may create the dashboard, so the format never changes.
"""
import argparse
import datetime as dt
import math
import json
import os
import re
import sys
import tempfile
import urllib.request

try:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
except ImportError:  # pragma: no cover
    sys.stdout.write("SETUP PROBLEM: the openpyxl package is missing. Run: pip install openpyxl\n")
    sys.exit(2)

HERE = os.path.dirname(os.path.abspath(__file__))


def _asset(name):
    """Find a template: skill layout (../assets) first, else next to the script or in the current
    folder (for chat tools such as Grok where the files are uploaded without folders)."""
    for d in (os.path.join(HERE, "..", "assets"), HERE, os.getcwd(), "/mnt/data", "/mnt/user-data"):
        f = os.path.join(d, name)
        if os.path.exists(f):
            return f
    return os.path.join(HERE, "..", "assets", name)


TEMPLATE = _asset("dashboard_template.xlsx")
HTML_TEMPLATE = _asset("dashboard_template.html")

HEADERS = [
    "Floor Name", "Workstream", "Target Start date", "Total days for work completion",
    "Target End Date", "Revised  dt 1", "Revised  dt 2", "Actual End dt", "UOM",
    "Planned Qty", "Consumed Qty", "Balance Qty", "Total ManPower by Workstream",
]
DASH_SHEET = "Dash Board"
FILL_LATE = "FFC7CE"      # light red: expected finish after the planned date
STONE_RFT_WIDTH_FT = 0.5  # 6-inch strips: 1 RFT of skirting / patti / edge / wall stone = 0.5 Sqft
SCOPE_WS = ("Stone", "Base work", "POP", "Water proofing")  # workstreams whose quantity scope is in the SCOPE tab
RATE_WINDOW_DAYS = 14     # expected finish uses the average daily output of the last 14 days of the DPR
IDLE_DAYS = 7             # "no progress" alert: nothing counted in the last 7 days of the DPR
NO_RECENT_WORK = "No recent work"
SLOW_TEXT = "Over 1 year"  # expected finish more than a year away at the current pace
DONE_TEXT = "Done"
IN_PROGRESS = "In Progress"
DONE_NO_DATE = "Completed(Date not mentioned)"
FILL_PROGRESS = "FFF2CC"  # light yellow
FILL_DONE = "E2EFDA"      # light green
DATE_FMT = "dd-mmm-yy"          # unambiguous on screen (01-Oct-26)

FLOORS = ["Basement", "Ground floor", "Stilt floor", "First floor",
          "Second floor", "Third floor", "Terrace"]
OTHERS = "Common / Others"

# Workstreams that have a schedule tab (used by the HTML dashboard).
# The Excel row order (which also has "Base work", filled from the DPR only) comes from the template.
WORKSTREAMS = ["Civil", "HVAC", "Electrical", "Plumber", "Stone", "POP", "Water proofing"]
DPR_TO_WS = [  # (pattern in the DPR "Workstream" text, dashboard workstream); others are skipped
    (r"^CIVIL", "Civil"), (r"^HVAC", "HVAC"), (r"^ELECT", "Electrical"), (r"^PLUMB", "Plumber"),
    (r"^STONE", "Stone"), (r"^BASE\s*WORK", "Base work"), (r"^POP", "POP"), (r"^WATER", "Water proofing"),
]
TAB_TO_WS = [  # (pattern in tab name, workstream)
    (r"CIVIL", "Civil"), (r"HVAC", "HVAC"), (r"ELECT", "Electrical"),
    (r"PLUMB", "Plumber"), (r"STONE", "Stone"), (r"POP|FRAMING", "POP"),
    (r"WATER", "Water proofing"),
]

FLOOR_PREFIX = [  # matched at the start of a label, upper-cased
    ("Basement", r"(?:BASEMENT|BSMT|LOWER\s+GROUND)"),
    ("Ground floor", r"(?:GROUND|G\.?\s?F\.?)"),
    ("Stilt floor", r"(?:STILT)"),
    ("First floor", r"(?:FIRST|1ST|F\.?\s?F\.?)"),
    ("Second floor", r"(?:SECOND|2ND|S\.?\s?F\.?)"),
    ("Third floor", r"(?:THIRD|3RD|T\.?\s?F\.?)"),
    ("Terrace", r"(?:TERRACE|ROOF)"),
]

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
PLACEHOLDERS = {"", "-", "--", "---", "----", "na", "n/a", "nil", "none", "nan", "."}


# ----------------------------------------------------------------------------
# Reading helpers
# ----------------------------------------------------------------------------
def clean(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r"[ \t]+", " ", str(v)).strip()


def is_blank(text):
    return clean(text).lower() in PLACEHOLDERS


def floor_of(label):
    """Return (floor, rest) if label starts with a floor name, else (None, label)."""
    up = clean(label).upper()
    for floor, pat in FLOOR_PREFIX:
        m = re.match(r"^" + pat + r"(?![A-Z])", up)
        if m:
            rest = up[m.end():].strip(" .-:")
            return floor, rest
    return None, up


def pure_floor(label):
    """'GROUND FLOOR', 'GF', 'Basement', 'Third floor' -> floor name; rooms -> None."""
    floor, rest = floor_of(label)
    if floor and rest in ("", "FLOOR", "FLR", "FLOOR AREA"):
        return floor
    return None


DATE_NUM = re.compile(r"(?<![\dA-Za-z])(\d{1,2})([./-])(\d{1,2})(?:\2(\d{4}|\d{2}))?(?!\d)")
DATE_MON1 = re.compile(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4}|\d{2})\b")
DATE_MON2 = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3})[a-z]*\.?,?[\s-]*(\d{4}|\d{2})?\b")


def make_date(d, m, y, ctx):
    try:
        return dt.date(y, m, d)
    except ValueError:
        if ctx is not None:
            ctx.append("not a real date")
        return None


def find_dates(text, ref_year, problems=None):
    """All dates in a text, read DAY first (as the site team writes them)."""
    text = clean(text)
    if not text:
        return []
    text = re.sub(r"(\d{1,2})([./-])(\d{1,2})(20\d\d)", r"\1\2\3\2\4", text)  # 12/102026
    found = []
    for m in DATE_MON1.finditer(text):
        mon = MONTHS.get(m.group(1).lower())
        if mon:
            y = int(m.group(3)); y = y + 2000 if y < 100 else y
            d = make_date(int(m.group(2)), mon, y, problems)
            if d:
                found.append((m.start(), d))
    if not found:
        for m in DATE_MON2.finditer(text):
            mon = MONTHS.get(m.group(2).lower())
            if mon:
                y = m.group(3)
                y = (int(y) + 2000 if int(y) < 100 else int(y)) if y else ref_year
                d = make_date(int(m.group(1)), mon, y, problems)
                if d:
                    found.append((m.start(), d))
    for m in DATE_NUM.finditer(text):
        day, mon, yr = int(m.group(1)), int(m.group(3)), m.group(4)
        if not (1 <= mon <= 12 and 1 <= day <= 31):
            continue
        y = (int(yr) + 2000 if int(yr) < 100 else int(yr)) if yr else ref_year
        d = make_date(day, mon, y, problems)
        if d:
            found.append((m.start(), d))
    found.sort(key=lambda x: x[0])
    return [d for _, d in found]


def is_completion(text):
    t = clean(text).lower()
    if not t:
        return False
    if any(w in t for w in ("to be", "after", "post ", "will", "awaited", "pending",
                            "completion", "not complet", "till")):
        return False
    return bool(re.search(r"\b(complet\w*|compelt\w*|complt\w*|done)\b", t))


# ----------------------------------------------------------------------------
# Loading the database
# ----------------------------------------------------------------------------
def _date_order_us(number_format):
    """True if an Excel number format shows month before day (e.g. mm/dd/yyyy)."""
    f = re.sub(r'"[^"]*"|\\.', "", number_format.lower())
    if "mmm" in f:
        return None  # month written as a name: unambiguous
    mi, di = f.find("m"), f.find("d")
    if mi == -1 or di == -1:
        return None
    return mi < di


def cell_display_text(cell):
    """Rebuild what the user SEES in Google Sheets for a cell."""
    v = cell.value
    if isinstance(v, (dt.datetime, dt.date)):
        us = _date_order_us(cell.number_format or "")
        if us is None:
            return v.strftime("%b %d, %Y")              # e.g. Aug 26, 2026
        if us:
            return "%02d/%02d/%d" % (v.month, v.day, v.year)  # as displayed (US order)
        return "%02d/%02d/%d" % (v.day, v.month, v.year)
    return clean(v)


def load_xlsx(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    tabs = {}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows():
            rows.append([cell_display_text(c) for c in row])
        while rows and not any(rows[-1]):
            rows.pop()
        tabs[ws.title] = rows
    title = wb.properties.title or os.path.splitext(os.path.basename(path))[0]
    return {"title": title, "tabs": tabs}


def fetch_sheet(url):
    m = re.search(r"/d/([a-zA-Z0-9_-]{20,})", url) or re.match(r"^([a-zA-Z0-9_-]{20,})$", url.strip())
    if not m:
        raise RuntimeError("That does not look like a Google Sheet link.")
    sid = m.group(1)
    export = "https://docs.google.com/spreadsheets/d/%s/export?format=xlsx" % sid
    req = urllib.request.Request(export, headers={"User-Agent": "b9-dashboard"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        ctype = r.headers.get("Content-Type", "")
    if not data.startswith(b"PK") or "html" in ctype:
        raise RuntimeError("Google did not send the file. The sheet is probably not shared "
                           "as 'Anyone with the link can view'.")
    fd, tmp = tempfile.mkstemp(suffix=".xlsx")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    src = load_xlsx(tmp)
    os.unlink(tmp)
    src["url"] = url
    return src


# ----------------------------------------------------------------------------
# Parsing one workstream tab
# ----------------------------------------------------------------------------
def workstream_of(tab):
    up = tab.upper()
    for pat, ws in TAB_TO_WS:
        if re.search(pat, up):
            return ws
    return None


def parse_tab(tab_name, rows, workstream, problems):
    """Return a list of item dicts for one tab."""
    width = max((len(r) for r in rows), default=0)
    rows = [list(r) + [""] * (width - len(r)) for r in rows]
    # header row: first row with a 'start' column
    hdr_i = None
    for i, r in enumerate(rows[:15]):
        if any("start" in clean(c).lower() for c in r):
            hdr_i = i
            break
    if hdr_i is None:
        problems.append((tab_name, None, "Could not find the 'Start Date' heading, so this tab was skipped."))
        return []
    hdr = [clean(c) for c in rows[hdr_i]]
    low = [h.lower() for h in hdr]
    start_c = next(i for i, h in enumerate(low) if "start" in h)
    end_c = next((i for i, h in enumerate(low) if i > start_c and ("end" in h or "finish" in h)), None)
    remark_c = next((i for i, h in enumerate(low) if "remark" in h), None)
    skip_c = {i for i, h in enumerate(low) if "rec" in h and "date" in h}  # e.g. Stone Rec.Date
    sno_c = {i for i, h in enumerate(low[:start_c]) if re.match(r"^(s\.?\s?no|sr\.?\s?no|sl\.?\s?no|#)", h)}
    label_cs = [i for i in range(start_c) if i not in sno_c]
    after_end = (end_c if end_c is not None else start_c) + 1
    review_cs = [i for i in range(after_end, remark_c if remark_c is not None else width) if i not in skip_c]
    extra_cs = list(range(remark_c + 1, width)) if remark_c is not None else []

    # Year used when a date is written without one: the most common year in the tab
    years = []
    for r in rows:
        for c in r:
            for m in re.finditer(r"(?:[./-])(20\d\d)\b", clean(c)):
                years.append(int(m.group(1)))
    ref_year = max(set(years), key=years.count) if years else dt.date.today().year

    def hdr_date(c):
        ds = find_dates(hdr[c], ref_year)
        return ds[0] if ds else None

    review_info = [(c, hdr[c] or "col %d" % (c + 1), hdr_date(c)) for c in review_cs]

    # Does this tab have a floor/area column filled on every row (like CIVIL)?
    multi = len(label_cs) >= 2
    explicit = False
    if multi:
        data_rows = [r for r in rows[hdr_i + 1:] if any(clean(r[c]) for c in label_cs[1:])]
        has_floor_sections = any(
            pure_floor(clean(r[label_cs[0]])) and not any(clean(x) for x in r[label_cs[0] + 1:])
            for r in rows[hdr_i + 1:])
        explicit = bool(data_rows) and not has_floor_sections and \
            all(clean(r[label_cs[0]]) for r in data_rows)

    cur_floor = pure_floor(hdr[label_cs[0]]) if label_cs and hdr[label_cs[0]] else None
    room, room_floor = None, None
    items = []

    for ri in range(hdr_i + 1, len(rows)):
        r = rows[ri]
        sheet_row = ri + 1
        labels = [clean(r[c]) for c in label_cs]
        data_cols = [start_c] + ([end_c] if end_c is not None else []) + review_cs + \
                    ([remark_c] if remark_c is not None else []) + extra_cs
        has_data = any(not is_blank(r[c]) for c in data_cols)
        nonempty = [l for l in labels if l]

        if not nonempty and not has_data:
            room, room_floor = None, None          # blank row ends a room block
            continue
        if not nonempty:
            continue

        # Long note written across the row (e.g. merged cell) -> site note
        if len(nonempty) == 1 and len(nonempty[0]) > 45 and not has_data:
            items.append(dict(tab=tab_name, row=sheet_row, workstream=workstream, floor=None,
                              area="Site note", item=nonempty[0][:250], note=True))
            continue

        # Section heading row (one label, nothing else)
        if len(nonempty) == 1 and not has_data:
            pf = pure_floor(nonempty[0])
            if pf:
                cur_floor, room, room_floor = pf, None, None
            else:
                fl, _ = floor_of(nonempty[0])
                room = nonempty[0]
                room_floor = fl if fl else cur_floor
            continue

        # ---- an item row ----
        if multi:
            first = labels[0]
            item = " ".join(l for l in labels[1:] if l)
            if first:
                pf = pure_floor(first)
                if pf:
                    floor, area = pf, None
                    cur_floor, room, room_floor = pf, None, None
                elif explicit:
                    floor, area = None, first          # e.g. Staircase / Lift -> Others
                    fl, _ = floor_of(first)
                    if fl:
                        floor, area = fl, first
                else:
                    fl, _ = floor_of(first)
                    room, room_floor = first, (fl if fl else cur_floor)
                    floor, area = room_floor, room
            else:
                floor = room_floor if room else cur_floor
                area = room
        else:
            item = labels[0]
            floor = room_floor if room else cur_floor
            area = room

        items.append(dict(
            tab=tab_name, row=sheet_row, workstream=workstream, floor=floor, area=area,
            item=item or "Whole floor", note=False,
            start=clean(r[start_c]), end=clean(r[end_c]) if end_c is not None else "",
            reviews=[(label, hd, clean(r[c])) for c, label, hd in review_info],
            remarks=" | ".join(x for x in ([clean(r[remark_c])] if remark_c is not None else []) +
                               [clean(r[c]) for c in extra_cs] if not is_blank(x)),
            ref_year=ref_year,
        ))
    return items


# ----------------------------------------------------------------------------
# Working out dates and status for one item
# ----------------------------------------------------------------------------
def fmt(d):
    return d.strftime("%d-%b-%y") if d else ""


def evaluate(it, today, problems):
    where = "%s row %d (%s)" % (it["tab"].strip(), it["row"], it["item"][:40])
    if it.get("note"):
        it.update(start_d=None, end_d=None, days=None, rev1=None, rev2=None, actual=None,
                  state="Note", status="Site note: " + it["item"])
        return it
    ry = it["ref_year"]

    def one_date(text, what):
        if is_blank(text):
            return None, None
        bad = []
        ds = find_dates(text, ry, bad)
        if ds:
            return ds[0], None
        if bad:
            problems.append((it["tab"], it["row"], "%s: '%s' is not a real date (%s)." % (where, text, what)))
        return None, text  # text such as 'wip'

    start_d, start_txt = one_date(it["start"], "start date")
    end_d, end_txt = one_date(it["end"], "end date")
    days = None
    if start_d and end_d:
        days = (end_d - start_d).days
        if days < 0:
            problems.append((it["tab"], it["row"],
                             "%s: end date %s is before start date %s - please check." % (where, fmt(end_d), fmt(start_d))))
            days = None

    # entries in time order: text in start/end columns, then each weekly review column
    entries = []
    for label, txt in (("Start", start_txt), ("End", end_txt)):
        if txt and not is_blank(txt):
            entries.append((label, None, txt))
    for label, hd, txt in it["reviews"]:
        if not is_blank(txt):
            entries.append((label, hd, txt))

    revisions, first_done, done_cell_date = [], None, None
    for label, hd, txt in entries:
        bad = []
        ds = find_dates(txt, hd.year if hd else ry, bad)
        if bad:
            problems.append((it["tab"], it["row"], "%s: '%s' contains a date that does not exist." % (where, txt)))
        if is_completion(txt):
            if first_done is None:
                first_done = (label, hd, txt)
                done_cell_date = ds[-1] if ds else hd
        elif ds:
            d = ds[-1]  # for a range like 15/10 - 21/10 the planned finish is the last date
            if not revisions or revisions[-1] != d:
                revisions.append(d)

    remarks = it["remarks"]
    last = entries[-1] if entries else None
    completed = bool(last and is_completion(last[2]))
    actual = done_cell_date if completed else None
    if not completed and remarks and is_completion(remarks.split("|")[0]):
        completed = True
        rd = find_dates(remarks.split("|")[0], ry)
        actual = rd[-1] if rd else done_cell_date
    if completed and not actual:
        problems.append((it["tab"], it["row"], "%s: marked completed but no completion date found." % where))

    revs = [d for d in revisions if d != end_d]
    rev1 = revs[0] if revs else None
    rev2 = revs[-1] if len(revs) > 1 and revs[-1] != rev1 else None
    due = rev2 or rev1 or end_d

    if completed:
        state = "Completed"
        line1 = "Completed" + (" on " + fmt(actual) if actual else " (date not given)")
    elif due and due < today and not entries and not remarks:
        state = "No update"
        line1 = "No update in sheet - target end %s has passed" % fmt(due)
    elif due and due < today:
        state = "Overdue"
        line1 = "OVERDUE - was due " + fmt(due)
    elif due:
        state = "On track"
        line1 = "In progress - due " + fmt(due)
    elif entries:
        state = "No date"
        line1 = "In progress - no target date"
    else:
        state = "Not started"
        line1 = "No update yet"
    lines = [line1]
    if last and not completed:
        lines.append("Latest (%s): %s" % (last[1].strftime("%d-%b") if last[1] else last[0], last[2]))
    if first_done and not completed:
        lines.append("Earlier marked '%s' (%s)" % (first_done[2], first_done[1].strftime("%d-%b") if first_done[1] else first_done[0]))
    if remarks:
        lines.append("Remarks: " + remarks)

    it.update(start_d=start_d, end_d=end_d, days=days, rev1=rev1, rev2=rev2, actual=actual,
              state=state, status="\n".join(lines), due=due, n_revs=len(revs),
              latest_text=last[2] if last else "", remarks_text=remarks)
    return it


# ----------------------------------------------------------------------------
# Action needed: fixed rules, most critical first
# ----------------------------------------------------------------------------
BLOCKER_WORDS = ("awaited", "await", "pending", "dependency", "depend", "habitat", "dwg", "drawing",
                 "confirmation", "clarity", "clear", "discussion", "shortage", "escalat", "tbd",
                 "approval", "decision", "hold", "not available", "delay due")
PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def _blocker(it):
    for txt in (it.get("latest_text", ""), it.get("remarks_text", "")):
        t = txt.lower()
        if txt and any(w in t for w in BLOCKER_WORDS):
            return " ".join(txt.split())
    return ""


def build_actions(items, problems, today):
    """One action per item at most, plus sheet fixes. Sorted most critical first."""
    acts = []
    for it in items:
        if it.get("note") or it["state"] == "Completed":
            continue
        floor = it["floor"] or OTHERS
        base = dict(floor=floor, ws=it["workstream"], sub=substream_name(it), tab=it["tab"].strip(), row=it["row"])
        late = (today - it["due"]).days if it.get("due") and it["state"] == "Overdue" else None
        blocker = _blocker(it)
        if it["state"] == "Overdue" and blocker:
            acts.append(dict(base, priority="Critical", days=late, kind="Blocked and overdue",
                             issue="%d days late (due %s). Blocked: \"%s\"" % (late, fmt(it["due"]), blocker[:120]),
                             action="Clear the blocker with the responsible party and fix a new finish date."))
        elif it["state"] == "Overdue" and late is not None and late > 30:
            acts.append(dict(base, priority="Critical", days=late, kind="Long overdue",
                             issue="%d days late (due %s)%s" % (late, fmt(it["due"]),
                                   ", revised %d times" % it["n_revs"] if it.get("n_revs", 0) >= 3 else ""),
                             action="Escalate: add manpower or resources and commit a firm finish date."))
        elif it["state"] == "Overdue":
            rev = it.get("n_revs", 0)
            acts.append(dict(base, priority="High", days=late, kind="Overdue",
                             issue="%d days late (due %s)%s" % (late, fmt(it["due"]),
                                   ", revised %d times" % rev if rev >= 3 else ""),
                             action="Push to finish; update the sheet with a realistic new date."))
        elif it["state"] == "No update" and it.get("end_d"):
            acts.append(dict(base, priority="High", days=(today - it["end_d"]).days, kind="No update",
                             issue="Target end %s has passed and nothing is written in the sheet" % fmt(it["end_d"]),
                             action="Get the status from site and record it in the sheet."))
        elif it["state"] == "On track" and it.get("due") and (it["due"] - today).days <= 7:
            d = (it["due"] - today).days
            acts.append(dict(base, priority="Medium", days=-d, kind="Due soon",
                             issue="Due in %d day%s (%s)" % (d, "" if d == 1 else "s", fmt(it["due"])),
                             action="Check materials and manpower are ready to finish on time."))
        elif it["state"] in ("No date", "Not started") and blocker:
            acts.append(dict(base, priority="Medium", days=None, kind="Blocked, no date",
                             issue="No target date. Waiting on: \"%s\"" % blocker[:120],
                             action="Clear the dependency and set a target date."))
        elif it["state"] in ("No date", "Not started"):
            acts.append(dict(base, priority="Low", days=None, kind="No target date",
                             issue="No target date in the sheet",
                             action="Set a target start and end date."))
    by_row = {(it["tab"].strip(), it["row"]): it for it in items}
    for tab, row, msg in problems:
        it = by_row.get((tab.strip(), row))
        acts.append(dict(floor=(it["floor"] or OTHERS) if it else OTHERS,
                         ws=it["workstream"] if it else (workstream_of(tab) or tab.strip()),
                         sub=substream_name(it) if it else "", tab=tab.strip(), row=row,
                         priority="Low", days=None, kind="Fix in sheet",
                         issue=(lambda m: m[:1].upper() + m[1:])(msg.split(": ", 1)[-1]),
                         action="Correct %s row %s in the database sheet." % (tab.strip(), row)))
    acts.sort(key=lambda a: (PRIORITY_ORDER[a["priority"]], -(a["days"] if a["days"] is not None else -10**6)))
    return acts


# ----------------------------------------------------------------------------
# Building the workbook
# ----------------------------------------------------------------------------
def substream_name(it):
    if it.get("note"):
        return "Site note"
    if it["area"]:
        area = it["area"]
        return "%s - %s" % (area, it["item"]) if it["item"] and it["item"] != "Whole floor" else area
    return it["item"]


def template_rows():
    """(floor, workstream, first_row_of_floor) in the exact order of the Excel template."""
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.worksheets[0]
    out, floor = [], ""
    for r in range(2, ws.max_row + 1):
        a, b = clean(ws.cell(r, 1).value), clean(ws.cell(r, 2).value)
        if not a and not b:
            continue
        first = bool(a)
        floor = a or floor
        out.append((floor, b, first))
    return out


def b_summ_done_no_date():
    it = dict(floor="Basement", workstream="HVAC", state="Completed",
              actual=None)
    try:
        return summarize([it], "Basement", "HVAC")["actual"] == DONE_NO_DATE
    except Exception:
        return False


def summarize(items, floor, ws_name):
    """Roll the items of one floor x workstream up into one dashboard row."""
    its = [i for i in items if not i.get("note") and i["floor"] == floor and i["workstream"] == ws_name]
    if not its:
        return None
    starts = [i["start_d"] for i in its if i.get("start_d")]
    ends = [i["end_d"] for i in its if i.get("end_d")]
    rev1s = [i["rev1"] for i in its if i.get("rev1")]
    lasts = [i.get("rev2") or i.get("rev1") for i in its if i.get("rev2") or i.get("rev1")]
    start, end = (min(starts) if starts else None), (max(ends) if ends else None)
    days = (end - start).days if start and end and end >= start else None
    if all(i["state"] == "Completed" for i in its):
        acts = [i["actual"] for i in its if i.get("actual")]
        actual = max(acts) if acts else DONE_NO_DATE
    else:
        actual = IN_PROGRESS
    rev1 = max(rev1s) if rev1s else None
    rev2 = max(lasts) if lasts else None
    pulled_in = None
    if rev1 and rev2 and rev2 < rev1:  # Rev 2 is never shown earlier than Rev 1
        pulled_in = [i for i in its if i.get("rev1") == rev1 and i.get("rev2") and i["rev2"] < rev1]
        rev2 = rev1
    return dict(start=start, end=end, days=days, rev1=rev1, rev2=rev2, pulled_in=pulled_in,
                actual=actual, n=len(its),
                done=sum(i["state"] == "Completed" for i in its))


# ----------------------------------------------------------------------------
# DPR (daily progress report) tab -> UOM, quantities, manpower
# ----------------------------------------------------------------------------
def is_copy_tab(tab):
    """A duplicated tab such as "Copy of DPR" or "CIVIL (2)"."""
    return bool(re.match(r"\s*COPY\s+OF\b", tab.upper()) or re.search(r"\(\d+\)\s*$", tab))


def is_dpr_tab(tab):
    return bool(re.search(r"\bDPR\b|DAILY\s+PROGRESS", tab.upper()))


def _num(v):
    t = clean(v).replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def _unit(u):
    t = re.sub(r"[^a-z]", "", clean(u).lower())
    if t in ("sqft", "sft", "sqf", "sq", "sqfeet", "squarefeet", "sqrft"):
        return "Sqft"
    if t in ("rft", "rmt", "rft", "runningfeet", "rf"):
        return "RFT"
    if t in ("no", "nos", "number", "numbers", "pcs"):
        return "Nos"
    return clean(u) if clean(u) else ""


def parse_dpr(rows, problems):
    """Return ({(floor, ws): {...}}, info)."""
    hdr_i = None
    for i, r in enumerate(rows[:10]):
        low = [clean(c).lower() for c in r]
        if any("workstream" in c for c in low) and any("manpower" in c for c in low):
            hdr_i = i
            break
    info = dict(dates=[], skipped_ws=set(), entries=0, rows=[])
    if hdr_i is None:
        problems.append(("DPR", None, "DPR tab: could not find the heading row (Workstream / Manpower), so it was skipped."))
        return {}, info
    low = [clean(c).lower() for c in rows[hdr_i]]
    col = lambda *keys: next((i for i, h in enumerate(low) if any(k in h for k in keys)), None)
    c_date, c_floor, c_ws = col("date"), col("floor"), col("workstream")
    c_mp, c_plan, c_done, c_unit = col("manpower"), col("planned"), col("completed", "consumed"), col("unit", "uom")
    c_act = col("activity", "work done")
    info["rows"] = []
    years = [int(m.group(1)) for r in rows for c in r for m in re.finditer(r"(?:[./ -])(20\d\d)\b", clean(c))]
    ref_year = max(set(years), key=years.count) if years else dt.date.today().year
    acc = {}
    cell = lambda r, c: r[c] if c is not None and c < len(r) else ""
    for ri in range(hdr_i + 1, len(rows)):
        r = rows[ri]
        ds = find_dates(cell(r, c_date), ref_year)
        if not ds:
            continue  # blank rows and DAILY TOTAL rows have no date
        d = ds[0]
        wraw = clean(cell(r, c_ws))
        wsn = next((w for pat, w in DPR_TO_WS if re.search(pat, wraw.upper())), None)
        if not wsn:
            if wraw:
                info["skipped_ws"].add(wraw.title())
            continue
        fl = pure_floor(cell(r, c_floor)) or floor_of(cell(r, c_floor))[0]
        if not fl and re.search(r"\bALL\b", clean(cell(r, c_floor)).upper()):
            continue  # site-wide entries ("All areas") belong to no single floor
        if not fl:
            problems.append(("DPR", ri + 1, "DPR row %d: floor '%s' not recognised." % (ri + 1, clean(cell(r, c_floor)))))
            continue
        info["entries"] += 1
        info["dates"].append(d)
        rest = floor_of(cell(r, c_floor))[1]
        second = floor_of(re.sub(r"^(TO|AND|&)\b\s*", "", rest))[0] if rest else None
        info["rows"].append(dict(d=d, floor=fl, ws=wsn, unit=_unit(cell(r, c_unit)), done=_num(cell(r, c_done)),
                                 act=clean(cell(r, c_act)), multi=bool(second), row=ri + 1))
        a = acc.setdefault((fl, wsn), dict(units={}, mp={}))
        mp = _num(cell(r, c_mp))
        if mp is not None:
            a["mp"][d] = a["mp"].get(d, 0) + mp
        u = _unit(cell(r, c_unit))
        plan, done = _num(cell(r, c_plan)), _num(cell(r, c_done))
        if u and (plan is not None or done is not None):
            q = a["units"].setdefault(u, dict(rows=0, plan=0.0, done=0.0))
            q["rows"] += 1
            q["plan"] += plan or 0
            q["done"] += done or 0
    out = {}
    for key, a in acc.items():
        unit = None
        if "Sqft" in a["units"]:
            unit = "Sqft"
        elif a["units"]:
            unit = max(a["units"], key=lambda k: a["units"][k]["rows"])
        q = a["units"].get(unit) if unit else None
        mp_days = [v for v in a["mp"].values() if v > 0]
        out[key] = dict(unit=unit or "", planned=q["plan"] if q else None, consumed=q["done"] if q else None,
                        manpower=math.ceil(sum(mp_days) - 1e-9) if mp_days else None,
                        mp_days=len(mp_days))
    return out, info


# ----------------------------------------------------------------------------
# SCOPE tab (total quantity per floor x workstream) + DPR progress
# ----------------------------------------------------------------------------
SCOPE_TO_WS = [(r"^STONE", "Stone"), (r"^BASE\s*WORK", "Base work"), (r"^POP", "POP"),
               (r"^WATER", "Water proofing"), (r"^M\.?\s*S\.?\s*LINTEL", "MS Lintel")]


def is_scope_tab(tab):
    return tab.strip().upper() == "SCOPE"


def parse_scope(rows, problems):
    """Return ({(floor, ws, part): {...}}, base_date). Rows that name no single floor are skipped."""
    hdr_i = next((i for i, r in enumerate(rows[:10])
                  if any("floor" in clean(c).lower() for c in r) and any("total" in clean(c).lower() for c in r)), None)
    if hdr_i is None:
        problems.append(("SCOPE", None, "SCOPE tab: could not find the heading row (Floor / Total Qty), so it was skipped."))
        return {}, None
    low = [clean(c).lower() for c in rows[hdr_i]]
    col = lambda *keys: next((i for i, h in enumerate(low) if any(k in h for k in keys)), None)
    c_fl, c_ws, c_part, c_unit = col("floor"), col("workstream"), col("part"), col("unit", "uom")
    c_tot, c_bef, c_rem = col("total"), col("done", "before"), col("remark")
    ds = find_dates(rows[hdr_i][c_bef], 2026) if c_bef is not None else []
    base = ds[0] if ds else None
    cell = lambda r, c: r[c] if c is not None and c < len(r) else ""
    out = {}
    for ri in range(hdr_i + 1, len(rows)):
        r = rows[ri]
        fl = pure_floor(cell(r, c_fl))
        wraw = clean(cell(r, c_ws)).upper()
        wsn = next((w for pat, w in SCOPE_TO_WS if re.search(pat, wraw)), None)
        tot = _num(cell(r, c_tot))
        if not fl or not wsn or tot is None:
            continue
        part = clean(cell(r, c_part)).title()
        out[(fl, wsn, part)] = dict(floor=fl, ws=wsn, part=part, unit=_unit(cell(r, c_unit)), total=tot,
                                    before=_num(cell(r, c_bef)) or 0.0, remark=clean(cell(r, c_rem)), row=ri + 1)
    return out, base


def classify_dpr(ws, unit, act):
    """How a DPR row counts towards SCOPE: (part, factor) to add qty * factor to that part,
    ("FINISH", 1) for stone finishing work in RFT (shown separately), or None (not counted)."""
    a = act.upper()
    if ws == "Stone":
        if unit == "Sqft":
            return ("", 1.0)
        if unit == "RFT":
            if re.search(r"GROOVE|FLUT|CUTTING|\bCUT\b", a):
                return ("FINISH", 1.0)
            if re.search(r"SKIRT|PATTI|EDGE|WALL|CLADD|NICHE|SILL", a):
                return ("", STONE_RFT_WIDTH_FT)
            return ("FINISH", 1.0)
        return None
    if unit != "Sqft":
        return None
    if ws == "Base work":
        return ("", 1.0)
    if ws == "POP":
        if "FRAM" in a:
            return ("Framing", 1.0)
        if "CEIL" in a:
            return ("Ceiling", 1.0)
        if re.search(r"PUNN|WALL|PUTT", a):
            return ("Wall", 1.0)
        return None
    if ws == "Water proofing":
        return ("", 1.0) if re.search(r"COAT|COSTING", a) else None
    return None


def _add_workdays(d, n):
    """n working days (Mon-Sat) after d."""
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() != 6:
            n -= 1
    return d


def expected_finish(balance, rate, last_date):
    if balance <= 0.005:
        return DONE_TEXT
    if not rate or rate <= 0 or not last_date:
        return NO_RECENT_WORK
    n = math.ceil(balance / rate - 1e-9)
    return SLOW_TEXT if n > 313 else _add_workdays(last_date, n)  # 313 working days = about a year


def scope_progress(scope, base, dpr_rows):
    """Done = SCOPE 'done before' + DPR completed qty from the base date (Sqft, see classify_dpr)."""
    prog = {k: dict(v, dpr=0.0, recent=0.0, idle_qty=0.0) for k, v in scope.items()}
    finishing, uncounted = {}, {}
    dates = sorted({r["d"] for r in dpr_rows})
    last = dates[-1] if dates else None
    w_start = last - dt.timedelta(days=RATE_WINDOW_DAYS - 1) if last else None
    i_start = last - dt.timedelta(days=IDLE_DAYS - 1) if last else None
    work_days = len([d for d in dates if d >= w_start]) if last else 0
    for r in dpr_rows:
        if r["ws"] not in SCOPE_WS or r["done"] is None or (base and r["d"] < base):
            continue
        c = classify_dpr(r["ws"], r["unit"], r["act"])
        why = None
        if c is None:
            why = "%s rows in %s or not a counted stage" % (r["ws"], r["unit"] or "no unit")
        elif r["multi"]:
            why = "rows covering several floors"
        if why:
            uncounted[why] = uncounted.get(why, 0) + 1
            continue
        if c[0] == "FINISH":
            finishing[r["floor"]] = finishing.get(r["floor"], 0) + r["done"]
            continue
        key = (r["floor"], r["ws"], c[0])
        if key not in prog:
            why = "%s %s%s: not in SCOPE" % (r["floor"], r["ws"], " " + c[0] if c[0] else "")
            uncounted[why] = uncounted.get(why, 0) + 1
            continue
        q = r["done"] * c[1]
        prog[key]["dpr"] += q
        if r["d"] >= w_start:
            prog[key]["recent"] += q
        if r["d"] >= i_start:
            prog[key]["idle_qty"] += q
    for p in prog.values():
        p["done"] = p["before"] + p["dpr"]
        p["over"] = 0.0
        if p["done"] > p["total"] + 0.005:  # never more than 100%: cap and flag it ("Fix in sheet")
            p["over"] = p["done"] - p["total"]
            p["done"] = p["total"]
        p["balance"] = p["total"] - p["done"]
        p["pct"] = p["done"] / p["total"] if p["total"] else None
        p["rate"] = p["recent"] / work_days if work_days else 0.0
        p["finish"] = expected_finish(p["balance"], p["rate"], last)
    order = {f: i for i, f in enumerate(FLOORS)}
    plist = sorted(prog.values(), key=lambda p: (order.get(p["floor"], 99), p["ws"], p["part"]))
    return dict(parts=plist, finishing=finishing, uncounted=uncounted, last=last, base=base, work_days=work_days)


def today_of(src):
    return src.get("_today") or dt.date.today()


def scope_rollup(sp):
    """Per (floor, workstream): sum the Sqft parts (POP ceiling + wall + framing)."""
    agg = {}
    for p in sp["parts"]:
        if p["ws"] not in SCOPE_WS or p["unit"] != "Sqft":
            continue
        a = agg.setdefault((p["floor"], p["ws"]), dict(total=0.0, done=0.0, rate=0.0, idle_qty=0.0, over=0.0, over_parts=[]))
        for k in ("total", "done", "rate", "idle_qty", "over"):
            a[k] += p[k]
        if p["over"]:
            a["over_parts"].append(p)
    for a in agg.values():
        a["balance"] = a["total"] - a["done"]
        a["pct"] = a["done"] / a["total"] if a["total"] else None
        a["finish"] = expected_finish(a["balance"], a["rate"], sp["last"])
    return agg


def planned_date(summ):
    """Latest planned date of a dashboard row: Revised 2, else Revised 1, else Target End."""
    if not summ:
        return None
    return summ.get("rev2") or summ.get("rev1") or summ.get("end")


def scope_actions(agg, items, sp):
    """Quantity alerts per floor x workstream (from SCOPE + DPR)."""
    acts, last = [], sp["last"]
    n0 = lambda v: "{:,.0f}".format(v)
    for (floor, wsn), a in sorted(agg.items(), key=lambda kv: (FLOORS.index(kv[0][0]), kv[0][1])):
        for p in a["over_parts"]:
            name = "%s %s%s" % (floor, wsn, " " + p["part"] if p["part"] else "")
            acts.append(dict(floor=floor, ws=wsn, sub="Quantity (SCOPE + DPR)", tab="SCOPE", row=p["row"],
                             priority="Medium", days=None, kind="Fix in sheet",
                             issue="%s: done %s sqft (%s before %s + %s in DPR) is more than the SCOPE total %s. "
                                   "Shown as 100%%." % (name, n0(p["total"] + p["over"]), n0(p["before"]),
                                                        fmt(sp["base"]) if sp["base"] else "the SCOPE date",
                                                        n0(p["dpr"]), n0(p["total"])),
                             action="Correct SCOPE row %d: raise Total Qty if this is extra work, or lower "
                                    "'Done before' if it was not all done by then." % p["row"]))
        if a["balance"] <= 0.005:
            continue
        plan = planned_date(summarize(items, floor, wsn))
        base = dict(floor=floor, ws=wsn, sub="Quantity (SCOPE + DPR)", tab="SCOPE", row=None)
        left = "%s sqft left (%d%% done)" % ("{:,.0f}".format(a["balance"]), round(100 * (a["pct"] or 0)))
        fin = a["finish"]
        if plan and ((isinstance(fin, dt.date) and fin > plan) or fin == SLOW_TEXT):
            wd = sum(1 for k in range((plan - last).days) if (last + dt.timedelta(days=k + 1)).weekday() != 6) \
                if plan > last else 0
            need = ("needs about %s sqft per working day to finish by %s" % ("{:,.0f}".format(a["balance"] / wd), fmt(plan))
                    if wd else "planned date %s has passed" % fmt(plan))
            when = "more than a year from now" if fin == SLOW_TEXT else "about " + fmt(fin)
            acts.append(dict(base, priority="High", days=(fin - plan).days if fin != SLOW_TEXT else 400,
                             kind="Slow progress",
                             issue="%s. At the current pace (%s sqft/day) it finishes %s, after the planned %s"
                                   % (left, "{:,.1f}".format(a["rate"]), when, fmt(plan)),
                             action="Add manpower: %s." % need))
        elif a["idle_qty"] <= 0 and plan and plan <= last:
            acts.append(dict(base, priority="High", days=(last - plan).days, kind="No progress",
                             issue="%s, nothing counted in the DPR in the last %d days, and the planned date %s has passed"
                                   % (left, IDLE_DAYS, fmt(plan)),
                             action="Restart the work or set a new realistic plan in the sheet."))
    return acts


def write_workbook(src, items, dpr, out_path):
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb.worksheets[0]
    ws.title = DASH_SHEET
    for name in wb.sheetnames[1:]:
        del wb[name]
    for c, h in enumerate(HEADERS, 1):
        if clean(ws.cell(1, c).value) != clean(h):
            raise RuntimeError("Template header changed at column %d" % c)
    agg = src.get("_scope_rollup") or {}
    layout = template_rows()
    for r in range(ws.max_row, 1, -1):
        ws.delete_rows(r)
    body_font = Font(name="Calibri", size=10)
    rows = []
    for i, (floor, wsn, first) in enumerate(layout, start=2):
        summ = summarize(items, floor, wsn)
        d = dpr.get((floor, wsn))
        q = agg.get((floor, wsn))
        rows.append(dict(floor=floor, ws=wsn, s=summ, d=d, q=q))
        ws.cell(i, 1, floor if first else None)
        ws.cell(i, 2, wsn)
        if summ:
            if summ["start"]:
                ws.cell(i, 3, summ["start"]).number_format = DATE_FMT
            if summ["days"] is not None:
                ws.cell(i, 4, summ["days"])
                # plain values, not formulas: phone and web previews don't calculate formulas
                ws.cell(i, 5, summ["start"] + dt.timedelta(days=summ["days"])).number_format = DATE_FMT
            elif summ["end"]:
                ws.cell(i, 5, summ["end"]).number_format = DATE_FMT
            if summ["rev1"]:
                ws.cell(i, 6, summ["rev1"]).number_format = DATE_FMT
            if summ["rev2"]:
                ws.cell(i, 7, summ["rev2"]).number_format = DATE_FMT
            if isinstance(summ["actual"], dt.date):
                ws.cell(i, 8, summ["actual"]).number_format = DATE_FMT
            else:
                ws.cell(i, 8, summ["actual"])
        if q:
            ws.cell(i, 9, "Sqft")
            ws.cell(i, 10, round(q["total"], 2))
            ws.cell(i, 11, round(q["done"], 2))
            ws.cell(i, 12, round(q["total"] - q["done"], 2))
            if d and d["manpower"] is not None:
                ws.cell(i, 13, d["manpower"])
        elif d:
            if d["unit"]:
                ws.cell(i, 9, d["unit"])
            if d["planned"] is not None:
                ws.cell(i, 10, d["planned"])
            if d["consumed"] is not None:
                ws.cell(i, 11, d["consumed"])
            if d["planned"] is not None and d["consumed"] is not None:
                ws.cell(i, 12, round(d["planned"] - d["consumed"], 2))
            if d["manpower"] is not None:
                ws.cell(i, 13, d["manpower"])
        for c in range(1, 14):
            cell = ws.cell(i, c)
            cell.font = body_font
            cell.alignment = Alignment(vertical="top")
        if summ:
            colour = FILL_PROGRESS if summ["actual"] == IN_PROGRESS else FILL_DONE
            ws.cell(i, 8).fill = PatternFill("solid", start_color=colour, end_color=colour)
    for col in "CEFGH":
        ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, 11.5)
    for key, dim in list(ws.column_dimensions.items()):  # the template groups columns (E:H); split them so H can be widened
        lo, hi = dim.min, dim.max
        if lo and hi and hi > lo:
            dim.max = lo
            for c in range(lo + 1, hi + 1):
                L = openpyxl.utils.get_column_letter(c)
                if L not in ws.column_dimensions or ws.column_dimensions[L].min != c:
                    ws.column_dimensions[L].width = dim.width
    ws.column_dimensions["H"].width = max(ws.column_dimensions["H"].width or 0, 27)
    wb.active = 0
    wb.save(out_path)
    return rows


# ----------------------------------------------------------------------------
# Interactive HTML dashboard (same data as the Excel)
# ----------------------------------------------------------------------------
def write_html(src, items, problems, changes, today, path):
    iso = lambda d: d.isoformat() if d else None
    data = {
        "title": src.get("title", ""),
        "url": src.get("url", ""),
        "refreshed": dt.datetime.now().strftime("%d-%b-%Y %H:%M"),
        "today": today.isoformat(),
        "floors": FLOORS + [OTHERS],
        "workstreams": WORKSTREAMS,
        "items": [],
        "changes": changes,
        "checks": [{"tab": t.strip(), "row": r, "msg": m} for t, r, m in problems],
        "actions": src.get("_actions", []),
        "scope": None,
    }
    sp = src.get("_scope")
    if sp:
        fin = lambda f: f.isoformat() if isinstance(f, dt.date) else f
        plans = {}
        for p in sp["parts"]:
            k = (p["floor"], p["ws"])
            if k not in plans:
                plans[k] = planned_date(summarize(items, p["floor"], p["ws"]))
        late = lambda f, k: bool(plans.get(k) and ((isinstance(f, dt.date) and f > plans[k]) or f == SLOW_TEXT))
        r2 = lambda v: round(v, 2) if v is not None else None
        data["scope"] = dict(
            base=iso(sp["base"]), last=iso(sp["last"]), width_ft=STONE_RFT_WIDTH_FT, window=RATE_WINDOW_DAYS,
            stale_days=(today - sp["last"]).days if sp["last"] else None,
            parts=[dict(floor=p["floor"], ws=p["ws"], part=p["part"], unit=p["unit"], total=r2(p["total"]),
                        before=r2(p["before"]), dpr=r2(p["dpr"]), done=r2(p["done"]), balance=r2(p["balance"]),
                        pct=p["pct"], finish=fin(p["finish"]), late=late(p["finish"], (p["floor"], p["ws"])))
                   for p in sp["parts"]],
            rollup=[dict(floor=k[0], ws=k[1], total=r2(a["total"]), done=r2(a["done"]), balance=r2(a["balance"]),
                         pct=a["pct"], finish=fin(a["finish"]), planned=iso(plans.get(k)), late=late(a["finish"], k))
                    for k, a in sorted((src.get("_scope_rollup") or {}).items(),
                                       key=lambda kv: (FLOORS.index(kv[0][0]), kv[0][1]))],
            finishing={f: r2(v) for f, v in sp["finishing"].items()})
    for it in items:
        due = it.get("due")
        data["items"].append({
            "floor": it["floor"] or OTHERS, "ws": it["workstream"], "sub": substream_name(it),
            "state": it["state"], "status": it["status"],
            "start": iso(it.get("start_d")), "end": iso(it.get("end_d")),
            "rev1": iso(it.get("rev1")), "rev2": iso(it.get("rev2")),
            "actual": iso(it.get("actual")), "due": iso(due),
            "days_late": (today - due).days if it["state"] == "Overdue" and due else None,
            "tab": it["tab"].strip(), "row": it["row"],
        })
    with open(HTML_TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    if "/*__B9_DATA__*/" not in page:
        raise RuntimeError("HTML template is missing its data slot")
    page = page.replace("/*__B9_DATA__*/", payload)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def check_html(path, n_items):
    errs = []
    with open(path, encoding="utf-8") as f:
        page = f.read()
    m = re.search(r'<script id="b9-data" type="application/json">(.*?)</script>', page, re.S)
    if not m:
        return ["HTML data block missing"]
    try:
        data = json.loads(m.group(1))
    except ValueError as e:
        return ["HTML data is not valid: %s" % e]
    if len(data.get("items", [])) != n_items:
        errs.append("HTML has %d items, expected %d" % (len(data.get("items", [])), n_items))
    if "/*__B9_DATA__*/" in page:
        errs.append("HTML data slot not filled")
    return errs


# ----------------------------------------------------------------------------
# Changes vs previous dashboard
# ----------------------------------------------------------------------------
def read_previous(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    if DASH_SHEET not in wb.sheetnames:
        return None
    ws = wb[DASH_SHEET]
    if clean(ws.cell(1, 3).value) != clean(HEADERS[2]):
        return None  # an older dashboard format
    out, floor = {}, ""
    for row in ws.iter_rows(min_row=2, values_only=True):
        floor = clean(row[0]) or floor
        val = lambda v: v.date() if isinstance(v, dt.datetime) else v
        out[(floor, clean(row[1]))] = dict(rev2=val(row[6]), actual=val(row[7]), consumed=row[10])
    return out


def diff(prev, rows):
    changes = []
    for r in rows:
        key = (r["floor"], r["ws"])
        old, s_ = prev.get(key), r["s"]
        if not old or not s_:
            continue
        label = "%s / %s" % key
        if isinstance(s_["actual"], dt.date) and not isinstance(old["actual"], dt.date):
            changes.append("COMPLETED: %s - on %s" % (label, fmt(s_["actual"])))
        if s_["rev2"] and old["rev2"] and s_["rev2"] != old["rev2"]:
            changes.append("DATE REVISED: %s - %s to %s" % (label, fmt(old["rev2"]), fmt(s_["rev2"])))
    return changes


def check_output(path, n_rows):
    errs = []
    wb = openpyxl.load_workbook(path)
    if wb.sheetnames != [DASH_SHEET]:
        errs.append("sheets are %s" % wb.sheetnames)
    ws = wb[DASH_SHEET]
    want_h = HEADERS
    got = [clean(ws.cell(1, c).value) for c in range(1, len(want_h) + 1)]
    if got != [clean(h) for h in want_h] or ws.max_column > len(want_h):
        errs.append("header row differs from the company format")
    if ws.max_row != n_rows + 1:
        errs.append("expected %d rows, found %d" % (n_rows + 1, ws.max_row - 1))
    seen_floors = [clean(ws.cell(r, 1).value) for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value]
    if seen_floors != FLOORS:
        errs.append("floor order is wrong: %s" % seen_floors)
    for r in range(2, ws.max_row + 1):
        if not clean(ws.cell(r, 2).value):
            errs.append("row %d has no workstream" % r)
        for c in (3, 6, 7):
            v = ws.cell(r, c).value
            if v is not None and not isinstance(v, (dt.date, dt.datetime)):
                errs.append("row %d col %d is not a date" % (r, c))
        h = ws.cell(r, 8).value
        if h is not None and not isinstance(h, (dt.date, dt.datetime)) and h not in (IN_PROGRESS, DONE_NO_DATE):
            errs.append("row %d Actual End is '%s'" % (r, h))
        if h is not None:
            want = FILL_PROGRESS if h == IN_PROGRESS else FILL_DONE
            if (ws.cell(r, 8).fill.start_color.rgb or "")[-6:] != want:
                errs.append("row %d Actual End colour is wrong" % r)
        for c in range(1, 14):
            if c != 8 and ws.cell(r, c).fill.fill_type:
                errs.append("row %d col %d should not be coloured" % (r, c))
        r1, r2 = ws.cell(r, 6).value, ws.cell(r, 7).value
        if r1 and r2 and r2 < r1:
            errs.append("row %d Revised dt 2 is earlier than Revised dt 1" % r)
        m = ws.cell(r, 13).value
        if m is not None and m != int(m):
            errs.append("row %d manpower is not a whole number" % r)
        c_, d_, e = ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value
        if isinstance(e, str):
            errs.append("row %d Target End is a formula (must be a value)" % r)
        elif c_ and d_ is not None and (e is None or (e - c_).days != d_):
            errs.append("row %d Target End is not Start + Total days" % r)
        j_, k_, l_ = (ws.cell(r, c).value for c in (10, 11, 12))
        if isinstance(l_, str):
            errs.append("row %d Balance is a formula (must be a value)" % r)
        elif j_ is not None and k_ is not None and (l_ is None or abs(j_ - k_ - l_) > 0.01):
            errs.append("row %d Balance is not Planned - Consumed" % r)
    return errs


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def run(src, out_path, today, previous=None, html_path=None):
    problems, items, tabs_read = [], [], []
    dpr, dpr_info = {}, None
    # Copies ("Copy of DPR", "CIVIL (1)") are scratch tabs: never read them, or they would
    # double-count items or replace the real DPR. With several DPR tabs, the one named
    # exactly "DPR" wins, else the one with the most entries.
    dpr_tabs = [t for t in src["tabs"] if is_dpr_tab(t) and not is_copy_tab(t)]
    best = None
    if dpr_tabs:
        exact = [t for t in dpr_tabs if t.strip().upper() == "DPR"]
        cands = exact or dpr_tabs
        parsed = {t: parse_dpr(src["tabs"][t], []) for t in cands}
        best = max(cands, key=lambda t: parsed[t][1]["entries"])
    scope, scope_base = {}, None
    src["_today"] = today
    for tab, rows in src["tabs"].items():
        if is_copy_tab(tab):
            tabs_read.append((tab, None, 0))
            continue
        if is_scope_tab(tab):
            scope, scope_base = parse_scope(rows, problems)
            tabs_read.append((tab, "SCOPE", len(scope)))
            continue
        if is_dpr_tab(tab):
            if tab == best:
                dpr, dpr_info = parse_dpr(rows, problems)
                tabs_read.append((tab, "DPR", dpr_info["entries"]))
            else:
                tabs_read.append((tab, None, 0))
            continue
        wsn = workstream_of(tab)
        if not wsn:
            tabs_read.append((tab, None, 0))
            continue
        its = parse_tab(tab, rows, wsn, problems)
        tabs_read.append((tab, wsn, len(its)))
        items.extend(its)
    src["_tabs_read"] = tabs_read
    src["_dpr_info"] = dpr_info
    for it in items:
        evaluate(it, today, problems)
    sp = scope_progress(scope, scope_base, (dpr_info or {}).get("rows", [])) if scope else None
    src["_scope"] = sp
    src["_scope_rollup"] = scope_rollup(sp) if sp else {}
    src["_actions"] = build_actions(items, problems, today)
    if sp:
        src["_actions"] = sorted(src["_actions"] + scope_actions(src["_scope_rollup"], items, sp),
                                 key=lambda a: (PRIORITY_ORDER[a["priority"]],
                                                -(a["days"] if a["days"] is not None else -10**6)))
    _LAST_ACTIONS[:] = src["_actions"]
    prev = read_previous(previous) if previous else None
    rows = write_workbook(src, items, dpr, out_path)
    changes = diff(prev, rows) if prev is not None else None
    src["_pulled_in"] = [(r["floor"], r["ws"], r["s"]) for r in rows if r["s"] and r["s"].get("pulled_in")]
    errs = check_output(out_path, len(rows))
    if html_path:
        write_html(src, items, problems, changes, today, html_path)
        errs += check_html(html_path, len(items))
    return items, rows, problems, changes, tabs_read, errs


def summary_text(src, items, problems, changes, tabs_read, out_path, errs, html_path=None):
    real = [it for it in items if not it.get("note")]
    lines = []
    if errs:
        lines.append("OUTPUT CHECK FAILED")
        lines += ["  - " + e for e in errs]
        return "\n".join(lines)
    lines.append("OUTPUT CHECK PASSED")
    lines.append("File: " + out_path)
    if html_path:
        lines.append("HTML: " + html_path)
    lines.append("Database: " + src.get("title", ""))
    lines.append("Items: %d | Completed: %d | On track: %d | Overdue: %d | No date / no update: %d" % (
        len(real), sum(i["state"] == "Completed" for i in real), sum(i["state"] == "On track" for i in real),
        sum(i["state"] == "Overdue" for i in real), sum(i["state"] in ("No date", "Not started", "No update") for i in real)))
    lines.append("By floor (items / completed / overdue):")
    for floor in FLOORS + [OTHERS]:
        fi = [i for i in real if ((i["floor"] == floor) if floor != OTHERS else i["floor"] is None)]
        if fi:
            lines.append("  %s: %d / %d / %d" % (floor, len(fi), sum(i["state"] == "Completed" for i in fi),
                                                sum(i["state"] == "Overdue" for i in fi)))
    di = src.get("_dpr_info")
    if di and di["dates"]:
        lines.append("DPR: %d entries, %s to %s (%d days)%s" % (
            di["entries"], fmt(min(di["dates"])), fmt(max(di["dates"])), len(set(di["dates"])),
            "; workstreams not on the dashboard (skipped): " + ", ".join(sorted(di["skipped_ws"])) if di["skipped_ws"] else ""))
    elif di is None:
        lines.append("DPR: no DPR tab found - UOM, quantity and manpower columns left blank.")
    sp = src.get("_scope")
    if sp:
        agg = src.get("_scope_rollup") or {}
        tot = sum(a["total"] for a in agg.values())
        done = sum(a["done"] for a in agg.values())
        lines.append("Quantity (SCOPE + DPR to %s): %s of %s sqft done (%d%%) for Stone, Base work, POP, Water proofing"
                     % (fmt(sp["last"]), "{:,.0f}".format(done), "{:,.0f}".format(tot), round(100 * done / tot) if tot else 0))
        if sp["last"] and (today_of(src) - sp["last"]).days > 3:
            lines.append("  DPR is not up to date: last entry %s (%d days ago), so 'No recent work' and finish dates use that date."
                         % (fmt(sp["last"]), (today_of(src) - sp["last"]).days))
        for (floor, wsn), a in sorted(agg.items(), key=lambda kv: (FLOORS.index(kv[0][0]), kv[0][1])):
            fin = a["finish"]
            lines.append("  %s %s: %s / %s sqft (%d%%), expected finish %s" % (
                floor, wsn, "{:,.0f}".format(a["done"]), "{:,.0f}".format(a["total"]),
                round(100 * (a["pct"] or 0)), fmt(fin) if isinstance(fin, dt.date) else fin))
        for a in agg.values():
            for p in a["over_parts"]:
                lines.append("  PLEASE CHECK SCOPE row %d (%s %s%s): done %s is more than total %s - shown as 100%%." % (
                    p["row"], p["floor"], p["ws"], " " + p["part"] if p["part"] else "",
                    "{:,.0f}".format(p["total"] + p["over"]), "{:,.0f}".format(p["total"])))
        if sp["finishing"]:
            lines.append("  Stone finishing work (groove / fluting / cutting, RFT, not in %%): %s" % ", ".join(
                "%s %s rft" % (f, "{:,.0f}".format(v)) for f, v in sp["finishing"].items()))
        if sp["uncounted"]:
            lines.append("  DPR rows not counted in quantities: %s" % "; ".join(
                "%s (%d)" % (k, v) for k, v in sorted(sp["uncounted"].items())))
    pulled = src.get("_pulled_in") or []
    if pulled:
        lines.append("Revised dt 2 set equal to Revised dt 1 (the latest revision in the sheet is EARLIER than the "
                     "first revision - please check for a typo):")
        for floor, wsn, sm in pulled:
            for i in sm["pulled_in"]:
                lines.append("  %s %s - %s: revised to %s, later to %s (%s tab, row %d)" % (
                    floor, wsn, i["item"][:40], fmt(i["rev1"]), fmt(i["rev2"]), i["tab"].strip(), i["row"]))
    ignored = [t for t, w, _ in tabs_read if not w]
    if ignored:
        lines.append("Tabs not used (not a workstream): " + ", ".join(ignored))
    overdue = sorted([i for i in real if i["state"] == "Overdue"], key=lambda i: i["due"])
    if overdue:
        lines.append("Most overdue:")
        for i in overdue[:8]:
            lines.append("  %s | %s | %s - was due %s" % (i["floor"] or OTHERS, i["workstream"], substream_name(i), fmt(i["due"])))
    if changes is not None:
        lines.append("Changes since previous dashboard: %d" % len(changes))
        lines += ["  " + c for c in changes[:25]]
        if len(changes) > 25:
            lines.append("  ... more in the HTML dashboard")
    acts = src.get("_actions", [])
    counts = {p: sum(a["priority"] == p for a in acts) for p in PRIORITY_ORDER}
    lines.append("Action needed: %d critical, %d high, %d medium, %d low" % (
        counts["Critical"], counts["High"], counts["Medium"], counts["Low"]))
    for a in acts[:8]:
        lines.append("  [%s] %s / %s / %s - %s -> %s" % (a["priority"], a["floor"], a["ws"], a["sub"], a["issue"], a["action"]))
    lines.append("Points to check in the database: %d" % len(problems))
    for tab, row, msg in problems[:15]:
        lines.append("  - " + msg)
    if len(problems) > 15:
        lines.append("  ... more in the HTML dashboard")
    return "\n".join(lines)


def self_test_source():
    return {"title": "Self-test schedule", "tabs": {
        "CIVIL ": [
            ["S.NO", "", "ITEMS", "START DATE", "FINISH DATE", "R1- 26.08.2026", "R2- 02.09.2026", "27/10/26", "REMARKS"],
            ["1", "Basement", "Plaster", "Aug 26, 26", "Aug 31, 26", "25.09.2026", "Completed", "", ""],
            ["2", "GF", "Brickwork", "Aug 27, 26", "Aug 30, 26", "17.09.2026", "", "", ""],
            ["3", "Staircase", "Main stairs plaster", "", "", "", "", "WIP", ""],
            ["4", "TF", "Plaster", "Aug 8, 26", "Aug 24, 26", "wip", "20.09.2026", "", "COMPLETED 26/10"],
        ],
        "HVAC": [
            [], ["HVAC WORK SCHEDULE"],
            ["", "", "Start Date", "End Date", "R1", "26/08 R2", "02/09", "REMARKS"],
            ["Ground Floor", "Copper Piping", "07/23/2026", "07/30/2026", "27-07-2026", "", "Completed", ""],
            ["", "Ducting", "08/03/2026", "08/10/2026", "08-08-2026", "31-08-2026", "15/10 - 21/10/2026", ""],
        ],
        "PLUMBER": [
            ["", "", "Start Date", "End Date", "02/09", "Remarks"],
            ["Ground Floor", "SOIL WASTE", "", "", "", "COMPLETED"],
            ["Second Floor"],
            ["GUEST TOILET", "PEX", "-", "-", "15-9-2026", ""],
            ["SONS TOILET (FIRST FLOOR) - PEX LINE TESTING TO BE COMPLETED ON 28/10/26"],
        ],
        "STONE": [
            ["", "Start Date", "End Date", "Stone Rec.Date", "R1 (2/9)", "R2 (9/9)", "REMARK"],
            ["GF GUEST TOILET"],
            ["FLOOR", "08/07/2026", "08/08/2026", "02/09/26", "-", "29/9 completed", ""],
            [],
            [" MAID'S TOILET"],
            ["FLOOR", "", "", "", "AT LAST", "", ""],
        ],
        "POP": [
            ["", "Start Date", "End Date", "02/09", "REMARK"],
            ["SECOND FLOOR"],
            ["MASTER ROOM", "29/10/2026", "06/10/2026", "COMPLETED", ""],
        ],
        "WATERPROOFING": [
            ["GROUND FLOOR", "Start Date", "End Date", "09/09", "27/10"],
            ["SIDE BALCONY", "19/09/26", "30/09/26", "", "COMPLETED"],
            ["THIRD FLOOR"],
            ["SPA TOILET", "", "", "AFTER 3/10", "27/10-5/11/26"],
        ],
        "MANPOWER": [["Date", "Count"]],
        "Copy of DPR": [["Date", "Area / Floor", "Area", "Workstream", "Activity / Work Done", "Manpower", "Planned Qty", "Completed Qty", "Unit"]],
        "Copy of CIVIL": [["S.NO", "ITEMS", "START DATE", "FINISH DATE", "REMARKS"], ["1", "Basement"], ["2", "Plaster", "Aug 26, 26", "Aug 31, 26", ""]],
        "DPR": [
            ["Date", "Area / Floor", "Area", "Workstream", "Activity / Work Done", "Manpower", "Planned Qty", "Completed Qty", "Unit"],
            ["02-Nov-26", "Basement", "He And She", "Stone", "Cladding", "15", "30", "25", "Sqft"],
            ["02-Nov-26", "Basement", "Lounge", "Stone", "Screeding", "", "50", "45", "Sqft"],
            ["02-Nov-26", "Basement", "Stairs", "Febricator", "Plates", "5", "4", "2", "Nos"],
            ["02-Nov-26", "FF", "Son's Toilet", "Stone", "Cutting", "", "-", "-", "LS"],
            ["02-Nov-26", "SF", "Pantry", "Electrical", "Wiring", "3", "160", "150", "RFT"],
            ["", "", "", "", "DAILY TOTAL MANPOWER", "23"],
            [],
            ["03-Nov-26", "Basement", "He And She", "Stone", "Cladding", "13", "20", "20", "sft"],
            ["03-Nov-26", "Basement", "Stairs", "Stone", "Edge", "", "10", "8", "RFT"],
            ["03-Nov-26", "GF", "Kitchen", "Basework", "Alu cutting", "4", "90", "80", "Sqft"],
            ["03-Nov-26", "Second Floor", "Pantry", "Electrical", "Wiring", "5", "100", "90", "RFT"],
            ["", "", "", "", "DAILY TOTAL MANPOWER", "22"],
            ["04-Nov-26", "GF", "Kitchen", "Basework", "Alu fixing", "5", "", "", "Sqft"],
            ["04-Nov-26", "GF", "Lobby", "POP", "Ceiling framing", "4", "60", "50", "Sqft"],
            ["04-Nov-26", "GF", "Lobby", "POP", "Skirting repair", "", "20", "20", "RFT"],
            ["04-Nov-26", "FF", "Toilet", "Stone", "Groove making", "", "30", "30", "RFT"],
        ],
        "SCOPE": [
            ["Floor", "Workstream", "Part", "Unit", "Total Qty", "Done before 02-Nov-26", "Remarks"],
            ["Basement", "Stone", "", "Sqft", "1000", "100", ""],
            ["Ground floor", "POP", "Ceiling", "Sqft", "400", "100", ""],
            ["Ground floor", "POP", "Framing", "Sqft", "200", "", ""],
            ["Ground floor", "Base work", "", "Sqft", "50", "", ""],
            ["Basement", "MS Lintel", "", "Kg", "443", "0", ""],
            ["All floors", "MS Lintel", "Fastener", "Nos", "1000", "0", ""],
        ],
    }}


def src_actions(items):
    return _LAST_ACTIONS


_LAST_ACTIONS = []


def self_test(out=None):
    out = out or os.path.join(tempfile.gettempdir(), "_b9_selftest.xlsx")
    today = dt.date(2026, 11, 1)
    html = os.path.splitext(out)[0] + ".html"
    src = self_test_source()
    items, rows, problems, changes, tabs_read, errs = run(src, out, today, html_path=html)
    scope_parts = {(p["floor"], p["ws"], p["part"]): p for p in src["_scope"]["parts"]}
    by = {(i["workstream"], i["floor"], substream_name(i)): i for i in items}
    rowmap = {(r["floor"], r["ws"]): r for r in rows}
    checks = [
        (by[("Civil", "Basement", "Plaster")]["state"] == "Completed", "civil completed"),
        (by[("Civil", "Basement", "Plaster")]["actual"] == dt.date(2026, 9, 2), "completion date from column header"),
        (by[("Civil", "Basement", "Plaster")]["days"] == 5, "total days"),
        (("Civil", None, "Staircase - Main stairs plaster") in by, "staircase goes to Others"),
        (by[("Civil", "Third floor", "Plaster")]["actual"] == dt.date(2026, 10, 26), "completion from remarks"),
        (by[("HVAC", "Ground floor", "Ducting")]["start_d"] == dt.date(2026, 3, 8), "US-shown date read day-first"),
        (by[("HVAC", "Ground floor", "Ducting")]["rev2"] == dt.date(2026, 10, 21), "range end used as revised date"),
        (by[("Plumber", "Second floor", "GUEST TOILET - PEX")]["rev1"] == dt.date(2026, 9, 15), "plumber room"),
        (by[("Stone", "Ground floor", "GF GUEST TOILET - FLOOR")]["actual"] == dt.date(2026, 9, 29), "date inside 'completed' text"),
        (("Stone", None, "MAID'S TOILET - FLOOR") in by, "room without floor goes to Others"),
        (any("before start" in p[2] for p in problems), "end-before-start flagged"),
        (by[("Water proofing", "Third floor", "SPA TOILET")]["rev2"] == dt.date(2026, 11, 5), "waterproofing third floor"),
        (by[("Water proofing", "Ground floor", "SIDE BALCONY")]["state"] == "Completed", "header-row floor"),
        (any(t == "MANPOWER" and w is None for t, w, _ in tabs_read), "unknown tab ignored"),
        (any(a["kind"] == "Fix in sheet" for a in src_actions(items)), "actions include sheet fixes"),
        (rowmap[("Basement", "Stone")]["d"]["planned"] == 100 and rowmap[("Basement", "Stone")]["d"]["consumed"] == 90, "DPR Sqft totals"),
        (rowmap[("Basement", "Stone")]["d"]["unit"] == "Sqft", "DPR prefers Sqft"),
        (rowmap[("Basement", "Stone")]["d"]["manpower"] == 28, "DPR manpower = total man-days"),
        (rowmap[("Second floor", "Electrical")]["d"]["unit"] == "RFT" and rowmap[("Second floor", "Electrical")]["d"]["manpower"] == 8, "DPR non-Sqft unit"),
        (rowmap[("Ground floor", "Base work")]["d"]["planned"] == 90, "Base work from DPR"),
        (rowmap[("Ground floor", "Base work")]["d"]["manpower"] == 9, "manpower summed over days"),
        (b_summ_done_no_date(), "Completed(Date not mentioned) when all done without dates"),
        (rowmap[("Ground floor", "HVAC")]["s"]["actual"] == IN_PROGRESS, "In Progress when not all done"),
        (rowmap[("Ground floor", "Water proofing")]["s"]["actual"] == dt.date(2026, 10, 27), "actual end when all done"),
        (rowmap[("Civil" and "Third floor", "Civil")]["s"]["actual"] == dt.date(2026, 10, 26), "civil third floor done"),
        (rowmap[("Basement", "Civil")]["s"]["start"] == dt.date(2026, 8, 26) and rowmap[("Basement", "Civil")]["s"]["days"] == 5, "min start / total days"),
        (not errs, "output check: %s" % errs),
        (len(scope_parts) == 5, "SCOPE: rows with one floor read, 'All floors' skipped"),
        (abs(scope_parts[("Basement", "Stone", "")]["done"] - 194) < 1e-6,
         "SCOPE stone done = before + DPR Sqft + edge RFT x %.1f" % STONE_RFT_WIDTH_FT),
        (scope_parts[("Ground floor", "POP", "Framing")]["done"] == 50
         and scope_parts[("Ground floor", "POP", "Ceiling")]["done"] == 100, "POP 'ceiling framing' counts as Framing"),
        (src["_scope"]["finishing"] == {"First floor": 30}, "stone groove RFT kept separate"),
        (rowmap[("Basement", "Stone")]["q"]["total"] == 1000, "Excel Planned Qty from SCOPE"),
        (rowmap[("Ground floor", "POP")]["q"]["total"] == 600 and rowmap[("Ground floor", "POP")]["q"]["done"] == 150,
         "POP parts summed per floor"),
        (rowmap[("Ground floor", "Base work")]["q"]["finish"] == DONE_TEXT
         and rowmap[("Ground floor", "Base work")]["q"]["pct"] == 1
         and rowmap[("Ground floor", "Base work")]["q"]["done"] == 50, "over 100% capped at 100%"),
        (any(a["kind"] == "Fix in sheet" and a["tab"] == "SCOPE" and a["ws"] == "Base work" for a in src_actions(items)),
         "over 100% flagged as Fix in sheet"),
        (isinstance(rowmap[("Basement", "Stone")]["q"]["finish"], dt.date), "expected finish is a date"),
        (expected_finish(100, 0, dt.date(2026, 11, 4)) == NO_RECENT_WORK and
         expected_finish(10, 5, dt.date(2026, 11, 7)) == dt.date(2026, 11, 10), "expected finish skips Sundays"),
    ]
    failed = [name for ok, name in checks if not ok]
    if failed:
        print("SELF-TEST FAILED: " + "; ".join(failed))
        return 1
    print("SELF-TEST PASSED (%d checks, %d dashboard rows)" % (len(checks), len(rows)))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Build the B9 Dashboard")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--fetch")
    g.add_argument("--xlsx")
    g.add_argument("--input")
    g.add_argument("--self-test", action="store_true")
    ap.add_argument("--output")
    ap.add_argument("--previous")
    ap.add_argument("--html", help="also write the interactive HTML dashboard here")
    ap.add_argument("--today")
    ap.add_argument("--url", help="sheet link to show in the log")
    ap.add_argument("--title", help="database name to show in the log")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(self_test(a.output))
    if not a.output or not (a.fetch or a.xlsx or a.input):
        print("Give one of --fetch / --xlsx / --input, and --output.")
        sys.exit(2)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    try:
        if a.fetch:
            src = fetch_sheet(a.fetch)
        elif a.xlsx:
            src = load_xlsx(a.xlsx)
        else:
            with open(a.input, encoding="utf-8") as f:
                src = json.load(f)
            src["tabs"] = {k: [[clean(c) for c in row] for row in v] for k, v in src["tabs"].items()}
    except Exception as e:  # plain message for the assistant
        print("READ FAILED: %s" % e)
        sys.exit(3)
    if a.url:
        src["url"] = a.url
    if a.title:
        src["title"] = a.title
    items, rows, problems, changes, tabs_read, errs = run(src, a.output, today, a.previous, a.html)
    print(summary_text(src, items, problems, changes, tabs_read, a.output, errs, a.html))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
