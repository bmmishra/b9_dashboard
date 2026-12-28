---
name: b9
description: B9 site progress dashboard. Reads the B9 work-schedule Google Sheet (the "database", one tab per workstream - Civil, HVAC, Electrical, Plumber, Stone, POP, Waterproofing) and rebuilds the B9 Dashboard Excel in the fixed company format, floor by floor, with target, revised and actual dates and the latest status of every item, plus an interactive HTML dashboard with a floor-by-floor Gantt timeline and filters. Use when the user types "/b9 refresh" or "/b9", or asks to refresh, update or rebuild the B9 dashboard, or asks what is completed, pending or overdue on the B9 site.
---

# B9 Dashboard

Users are **non-technical site and office staff**. When talking to them:
- Use plain, short English.
- Never show JSON, code, file paths or error traces. If something fails, fix it yourself and retry.
- If you need something from the user, ask in one fill-in message (templates below).

## Commands

| Command | What it does |
|---|---|
| `/b9 refresh` | Reads the latest database sheet and gives the updated **B9 Dashboard** Excel, the **interactive HTML dashboard**, and a short summary in chat |
| `/b9 refresh <sheet link>` | The same, but for a different sheet link (for example a new month's sheet) |
| `/b9` alone | Treat it as `/b9 refresh` |

You can also answer questions like "what is overdue on the second floor?". If there is no dashboard in this chat yet, run a refresh first, then answer from the dashboard.

## THE GOLDEN RULES

1. **Read only.** Never edit, sort or write to the database Google Sheet.
2. **The format never changes.** Create the Excel **and** the HTML dashboard **only** with `scripts/build_dashboard.py` (the HTML comes from `assets/dashboard_template.html`). Never build or edit either file any other way: no manual cell edits, no hand-written HTML or artifact versions of the dashboard, and no "fixing" a figure by hand.
3. **Never hand over a failed file.** If the script prints `OUTPUT CHECK FAILED` or `READ FAILED`, don't give the file to the user. Fix the input (read the sheet again another way) and re-run.
4. **Never invent data.** Every date and status comes from the sheet, through the script.

**Outputs of every refresh:**
1. **Excel** `B9_Dashboard_<DD-Mon-YYYY>.xlsx`: the company format. It gives the gist: **one row per Floor × Workstream** (no item-level rows), with dates rolled up from the workstream tabs and UOM, quantities and manpower from the **DPR** tab.
2. **HTML** `B9_Dashboard_<DD-Mon-YYYY>.html`: the same data, interactive. It shows **one floor at a time** (Basement first; floor tabs to switch): a **Gantt timeline** with Workstream and Substream columns and one bar row per substream (planned vs actual or latest revised dates, a today line, overdue items still open), a full item table, and at the end **Action needed**: the most critical things to act on, ranked Critical → High → Medium → Low, for the selected floor or all floors. It has filters for floor, workstream, status and search (the timeline, table and actions follow them) and a CSV download. No KPI tiles. It's one self-contained file: it opens in any browser, works offline and can be shared on WhatsApp or email.

The Excel has exactly **1 sheet, "Dash Board"**, laid out row for row as `assets/dashboard_template.xlsx` (7 floors × 8 workstreams, including Base work). There are no extra sheets. Action needed and the points to check appear in the HTML and the chat summary.

How the script reads the sheet is described in `reference/reading-rules.md`. Read it if a user asks why an item shows a certain date or status.

---

## `/b9 refresh`: step by step

### Step 1: Which sheet?

The database link is fixed in `reference/source.json` (`sheet_url`). **Always use it, and never ask the user for a link.**
Use a different link only if the user puts one in their message (`/b9 refresh <link>`).

### Step 2: Get the latest data (try in this order, and stop at the first that works)

Make a working folder, e.g. `/tmp/b9/`.

**A. Direct download** (fastest; works when the sheet is shared as "Anyone with the link can view"):
```
python3 scripts/build_dashboard.py --fetch "<link>" --title "<sheet name if known>" --url "<link>" --output <out.xlsx> [--previous <old.xlsx>]
```
If it prints `READ FAILED` (no network access, or the sheet isn't shared by link), go to B.

**B. Google Drive connector** (if available): download the file with the export type
`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`. If you get the file in the code environment, run the script with `--xlsx <that file>` instead of `--fetch`. Use the file's title as `--title`.

**C. Google Sheets connector** (if available):
1. Get the spreadsheet's tab names and title.
2. For **every** tab, read all values (for example `'CIVIL '!A1:AH1000`; keep tab names exactly, including spaces).
3. Write them to `/tmp/b9/raw.json` as `{"title": "...", "url": "...", "tabs": {"<tab name>": [[row 1 cells], [row 2 cells], ...]}}`. Copy each cell's text **exactly as returned**: same text, same order, empty cells as `""`. Don't correct, translate or reformat anything; the script handles dates and spelling.
4. Run the script with `--input /tmp/b9/raw.json`.

**D. Ask the user** (last resort). Send this and wait:
```
📊 I couldn't open the sheet directly. Please:

1. Open the B9 Google Sheet
2. Click File → Download → Microsoft Excel (.xlsx)
3. Attach the downloaded file here
```
Then run with `--xlsx <attached file>`.

### Step 3: Build

- Output files: `--output /mnt/user-data/outputs/B9_Dashboard_<DD-Mon-YYYY>.xlsx --html /mnt/user-data/outputs/B9_Dashboard_<DD-Mon-YYYY>.html` (today's date, e.g. `B9_Dashboard_03-Dec-2026`). **Always pass `--html`.**
- **`--previous`**: if an earlier B9 dashboard exists in this chat, or the user attached one, pass it. The script then lists what changed (newly completed, newly overdue, revised dates, new or removed items).
- `--today` is normally left out (it defaults to today).
- The script checks its own output. Only `OUTPUT CHECK PASSED` means the file can be given to the user.

### Step 4: Reply in chat (use this layout and keep it short)

```
✅ B9 Dashboard refreshed: <date>
Source: <sheet name>

📌 Overall: <items> items · <completed> completed · <overdue> overdue · <no date> with no date/update

| Floor | Items | Completed | Overdue |
|---|---|---|---|
| ... one line per floor, from the script output ... |

🚨 Action needed (from the script's "Action needed" lines; top 5)
- [Critical] <floor> · <workstream> · <item>: <issue> → <action>

📐 Quantity (from the script's "Quantity" line): overall sqft done and %, then the floors/workstreams whose expected finish is late; mention "DPR is not up to date" if the script says so
🔄 Changes since last dashboard   ← only if --previous was used
- ...

📝 Please check in the sheet   ← only if the script listed points
- <plain-English point, e.g. "POP, Master Room (2nd floor): end date is before start date">
- <also any "Revised dt 2 set equal to Revised dt 1" lines: the item's revised date went earlier, possibly a typo>

📥 Excel (company format): <link to the .xlsx>
📊 Interactive dashboard: <link to the .html>. Open it in a browser; pick a floor from the tabs, use the filters at the top, hover a timeline bar to see its dates, and click a column heading to sort.
```

Then, in one line: *"Type **/b9 refresh** any time to get the latest."*

---

## Answering follow-up questions

- Answer from the latest dashboard in this chat. Read it with openpyxl, but don't change it.
- "Overdue" means not completed, and the latest planned date (Revised dt 2, else Revised dt 1, else Target End) has passed.
- If the user says a figure is wrong, explain where it comes from (tab, row and the text in the sheet, from `reference/reading-rules.md`). Suggest correcting it **in the database sheet**, then running `/b9 refresh` again. Never edit the dashboard by hand.
- If the user asks for a change to the dashboard layout or the rules, tell them it needs an update to the B9 skill by the person who maintains it (see HANDOFF.md in the project).

## Notes

- Columns **UOM, Planned Qty, Consumed Qty, Balance Qty** and **Total ManPower by Workstream** come from the **DPR** tab. DPR workstreams that aren't on the dashboard (e.g. Tile, Painter, Granite) are skipped and listed in the script output. This is expected.
- For **Stone, Base work, POP and Water proofing** the **SCOPE** tab gives the total quantity: Planned Qty = SCOPE total, Consumed Qty = done before + DPR since (no extra Excel columns), and a Quantity progress card in the HTML (Floor, Workstream, Planned, Completed, Remaining, % completed), followed by a Workstream total card (all floors added up per workstream). In the HTML All items table the Substream column is called **Activity**. Stone RFT is converted at 6 inches (0.5 Sqft per RFT) for skirting/patti/edge/wall stone; groove, fluting and cutting are not counted. Rules in `reference/reading-rules.md`.
- The **VENDORS** tab is never read. Never show vendor names or phone numbers.
- Other tabs that aren't a workstream, DPR or SCOPE are skipped and listed under "Tabs not used".
