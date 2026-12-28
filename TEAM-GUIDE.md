# B9 Dashboard: Guide for the Team

## One-time setup (5 minutes, done once on the team's Claude account)

1. Open **claude.ai** → click your name (bottom-left) → **Settings** → **Capabilities**.
2. Turn **ON** "Code execution and file creation". It's needed to create the Excel.
3. Under **Skills**, click **Upload skill** and choose `b9.zip` (download it from the GitHub repo: `dist/b9.zip` → **Download raw file**).
4. Make sure the **b9** skill is switched **ON**.
5. Choose **one** of these so Claude can read the B9 sheet:
   - **Easiest:** in the Google Sheet, click **Share → General access → "Anyone with the link" → Viewer**. Then, in **Settings → Capabilities → Code execution**, allow network access to `docs.google.com` and `googleusercontent.com`.
   - **Keeps the sheet private:** **Settings → Connectors → Google Drive** → **Connect**, using a Google account that can open the sheet.
   - If neither is done, Claude will ask you to download the sheet as Excel and attach it. That works too, just with one extra step.

## Daily use: one command

Type: **`/b9 refresh`**

You get:
- the **B9 Dashboard** Excel to download (the company format, every time)
- an **interactive dashboard (.html)**. Open it in any browser (phone or laptop); no login and no internet needed. It shows:
  - **one floor at a time**: Basement first; click a floor tab (or pick it in Floor) to switch
  - a **timeline (Gantt chart)** for every item:
    - grey box = planned (target start → target end), ◆ = target end
    - coloured bar = actual: green completed (to actual end), blue in progress, red overdue (to the latest revised date)
    - red dashed line = still open after the due date, up to today
    - purple line = today
    - columns: Workstream, Substream, then the timeline bar for each substream
    - hover a bar to see all its dates
  - the full item list
  - **Action needed** (at the end): the most critical things to act on, for the selected floor (tick "All floors" to see everything):
    - 🔴 **Critical**: overdue and blocked (e.g. "DMX Wire Awaited", "Habitat confirmation"), or more than 30 days late
    - 🟠 **High**: overdue, or past its target with no update in the sheet
    - 🟡 **Medium**: due within 7 days, or waiting on something with no date
    - ⚪ **Low**: no target date, or a mistake to fix in the sheet
    - each row says what the issue is and what action to take; the top 10 show first, and "Show all" lists the rest
  - **filters**: floor, workstream, status and search. The timeline and the list both follow the filters. Click a column heading to sort. "Download filtered list (CSV)" saves what you see.
  - you can forward the .html file on WhatsApp or email; it opens on its own
- a short summary in chat: totals per floor, the most overdue items, what changed since the last dashboard, and anything in the sheet that looks wrong

Tips:
- **Want to see what changed since last time?** Attach the previous dashboard Excel in the same message as `/b9 refresh`.
- **Using a new sheet (e.g. a new month)?** Type `/b9 refresh` followed by the new link.
- You can ask normal questions, for example:
  - "What is overdue on the second floor?"
  - "Which HVAC items are still open?"
  - "Why is Stone, FF Guest Toilet wall overdue?"

## What's in the Excel

One sheet, **Dash Board**, to get the gist quickly: **one row per floor and workstream** (Basement → Terrace; Civil, HVAC, Electrical, Plumber, Stone, Base work, POP, Water proofing).

| Column | Shows |
|---|---|
| Target Start / Target End | Earliest start and latest end of that workstream on that floor |
| Revised dt 1 / 2 | Latest first revision / latest last revision (Revised 2 is never earlier than Revised 1) |
| Actual End dt | The finish date when **all** its work is completed (green cell), or "Completed(Date not mentioned)" if the sheet gives no date; otherwise **In Progress** (yellow cell) |
| UOM, Planned / Consumed / Balance Qty | From the **DPR** tab, total of all days (Sqft where available) |
| Total ManPower | From the **DPR** tab, total man-days (manpower added up over all days) |

For Stone, Base work, POP and Water proofing the Planned Qty is the full scope from the **SCOPE** tab and Consumed Qty is the work done before 2 Nov plus the DPR since. Stone in running feet (skirting, patti, edge, wall stone) is counted as 6 inches wide (1 RFT = 0.5 Sqft); groove, fluting and cutting are not counted. The HTML has a **Quantity progress** table (Floor, Workstream, Planned, Completed, Remaining, % completed) and below it a **Workstream total** table: total Planned and Completed of each workstream over all floors. In the All items table the item name column is called **Activity**.

Item-by-item detail, the timeline and Action needed are in the HTML dashboard.

Status words in the HTML:
- **Completed on …**: done.
- **OVERDUE – was due …**: not done, and the latest planned date has passed.
- **In progress – due …**: not done, still within the planned date.
- **No update in sheet**: the item has dates, but nobody has written an update.
- **Not in schedule**: the sheet has no work for that workstream on that floor.


## For the person who updates the database sheet

The dashboard is only as good as the sheet. Please:

1. **Write dates day first**: `06/10/2026` or `06.10.2026` for 6 October.
2. **When work is done, write the date with it**: `Completed on 14/09/2026`. If you only write "Completed", the dashboard uses the date of that week's column.
3. **Planned dates you don't want counted as done**: write "to be completed by 28/10" or "28/10 completion". These count as planned dates, not completions.
4. **Keep floor names at the start**: `GF GUEST TOILET`, `FIRST FLOOR`, `Basement`, and so on. Rooms without a floor name (like "MAID'S TOILET" in the Stone tab) go to "Common / Others".
5. **Add new weekly columns before the "Remarks" column**, with the review date in the heading (for example `03/11`).
6. **Don't rename the tabs.** The words CIVIL, HVAC, ELECTRICAL, PLUMBER, STONE, POP and WATERPROOFING tell Claude which workstream a tab is.

If the dashboard shows something under **"Please check in the database sheet"**, fix it in the sheet and run `/b9 refresh` again.

Claude never changes the database sheet. It only reads it.
