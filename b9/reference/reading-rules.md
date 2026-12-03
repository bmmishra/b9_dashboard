# How the B9 database sheet is read

`scripts/build_dashboard.py` applies these rules. Use this page to explain a figure to a user.

## Tabs → workstreams

| Tab name contains | Workstream on the dashboard |
|---|---|
| CIVIL | Civil |
| HVAC | HVAC |
| ELECT | Electrical |
| PLUMB | Plumber |
| STONE | Stone |
| POP or FRAMING | POP |
| WATER | Water proofing |

Other tabs (for example a future MANPOWER tab) are skipped and listed in the Refresh Log.
"Base work" is not on the dashboard.

## Columns in each tab

- **Heading row**: the first row that has a "Start" column. Rows above it (titles) are ignored.
- **Start / End**: the "Start…" column and the next "End…" or "Finish…" column.
- **Weekly review columns**: every column after End and before "Remarks". The column heading's date (for example `R2- 02.09.2026`, `16/09`, `R1 (2/9)`) is the review date.
- **Remarks**: the "Remark(s)" column, plus any filled cells to its right.
- Ignored: "S.No" and "Stone Rec. Date".

## Floor and item

- The 7 floors are Basement, Ground, Stilt, First, Second, Third and Terrace. They're recognised from words like GF, FF, SF, TF, "Ground Floor", "BASEMENT", including prefixes such as "SF MASTER TOILET".
- **A floor heading row** (only a floor name, nothing else) sets the floor for the rows below it.
- **A room heading row** (one label, nothing else, e.g. "GF GUEST TOILET") sets the room for the rows below it, until a blank row.
- **CIVIL style** (a floor/area column filled on every row): areas that aren't a floor (Staircase, Lift, De-shuttering, Neighbour side) go to **Common / Others**.
- **Rooms without a floor in their name** (e.g. "MAID'S TOILET" in the Stone tab, which has no floor headings) also go to **Common / Others**.
- **Long notes written across a row** (Plumber notes) appear as "Site note" under Common / Others.
- **Substream** = room + item (e.g. `GF GUEST TOILET - FLOOR`), or just the item.

## Dates

- The site team writes dates **day first** (06/10 = 6 October). The sheet's cell format is US (month first), so a typed `02-09-2026` is *stored* as 9 Feb but *shown* as `02-09-2026`. The script reads what is **shown**, day first, so it gets 2 September.
- If a date has no year, the year comes from the column heading, else from the most common year in the tab.
- **Ranges** like `15/10 - 21/10/2026`: the **last** date is the planned finish.
- Impossible dates (e.g. 31/11/26) are skipped and listed under "Please check".

## Dashboard columns

| Column | Rule |
|---|---|
| Target Start date | Start column |
| Total days | End − Start (left blank if the end is before the start, and flagged) |
| Target End Date | Formula `= Start + Total days`; just the End date if there is no start |
| Revised dt 1 | The **first** planned date written in the review columns that differs from Target End |
| Revised dt 2 | The **latest** planned date in the review columns (blank if same as Revised dt 1) |
| Actual End dt | Only when the item is complete. The date written in the "completed" cell (e.g. "Completed on 14.09.2026", "29/9 completed"). Else the date of the review column where "Completed" first appears. Else the date in a "COMPLETED 26/10" remark. |
| Status / Activity | Line 1: Completed / OVERDUE / In progress / No update. Then the latest entry, any earlier completion note, and Remarks. |
| UOM, Qty columns, ManPower | Blank (not in the database yet) |

## What counts as "Completed"

- Text with completed / complete / compelted / completd / done counts, unless it also says "to be", "after", "post", "will", "awaited", "pending" or "completion". So "28/10 TO BE COMPLETED" and "1/11/26 COMPLETION" are planned dates, not completions.
- An item is **completed** only if its **latest** entry is a completion, or its Remarks start with one.
- If it was marked completed earlier but later columns have new dates, it shows as *not* completed, with "Earlier marked …" in the status.

## HTML dashboard

- One floor at a time (Basement first; floor tabs to switch). The heading shows that floor's item count, % completed and overdue count.
- Timeline columns: Workstream | Substream | bar.
  - Grey box = Target Start → Target End; ◆ = Target End.
  - Bar = Target Start (or Revised 1) → Actual End (completed) or the latest revised date (others), coloured by status.
  - Red dashed = still open from the due date to today. Purple line = today.
- The timeline and the item table follow every filter (floor, workstream, status, search).

## Action needed (fixed rules, one action per item, most critical first)

| Priority | When | Suggested action |
|---|---|---|
| Critical | Overdue **and** the latest entry or remarks mention a blocker (awaited, pending, dependency, Habitat, drawing/DWG, confirmation, clarity, discussion, shortage, escalation, approval, hold…) | Clear the blocker and fix a new finish date |
| Critical | Overdue by more than 30 days | Escalate: add manpower or resources and commit a firm finish date |
| High | Overdue (30 days or less); "revised n times" is added when it has slipped 3+ times | Push to finish; update the sheet with a realistic date |
| High | Has a target end that has passed, but nothing written in the sheet | Get the status from site and record it |
| Medium | In progress and due within 7 days | Check materials and manpower are ready |
| Medium | No target date but waiting on a blocker | Clear the dependency and set a target date |
| Low | No target date | Set target start and end dates |
| Low | Data problem in the sheet (see "Please check") | Correct that tab and row |

Within each priority, the most days late come first. Completed items never appear.
The same list appears in the HTML dashboard (bottom), the Excel Refresh Log, and the chat summary.

## Status words

| Status line | Meaning |
|---|---|
| Completed on … | Done |
| OVERDUE - was due … | Not done, and the latest planned date (Revised 2 → Revised 1 → Target End) has passed |
| In progress - due … | Not done; the latest planned date is still ahead |
| In progress - no target date | There are updates, but no planned date anywhere |
| No update in sheet - target end … has passed | Has target dates, but nothing has been written in the review columns |
| No update yet | Nothing written at all |
| Not in schedule | This floor has no items for that workstream in the database |
