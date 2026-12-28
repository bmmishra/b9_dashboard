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

A tab named **DPR** (daily progress report) feeds the UOM, quantity and manpower columns (see below). Other tabs are skipped and listed in the chat summary.
"Base work" has no schedule tab; on the Excel only its DPR columns fill.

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

## Excel dashboard: one row per Floor × Workstream

The rows and their order come from the template (7 floors × 8 workstreams: Civil, HVAC, Electrical, Plumber, Stone, Base work, POP, Water proofing). Each row rolls up all items of that workstream on that floor:

| Column | Rule |
|---|---|
| Target Start date | **Earliest** item start |
| Total days | Target End − Target Start |
| Target End Date | Start + Total days, written as a **value** (not a formula, so phone and web previews show it); just the latest end if there is no start |
| Revised dt 1 | **Latest** of the items' first revisions |
| Revised dt 2 | **Latest** of the items' last revisions (an item revised once counts that revision as its last). **Never earlier than Revised dt 1**: if it would be, it shows the Revised dt 1 date and the item is listed under "Please check" (its date went backwards, often a typo). |
| Actual End dt | If **every** item is completed: the latest actual end (or **"Completed(Date not mentioned)"** if no dates were given), cell coloured **light green**. Otherwise **"In Progress"**, cell coloured **light yellow**. Blank and uncoloured if the floor has no items for that workstream. Only this cell is coloured, not the row. |
| UOM | Stone, Base work, POP, Water proofing: **Sqft** from the SCOPE tab (see below). Others from the DPR: **Sqft** if that floor × workstream has any Sqft rows, else its most common unit |
| Planned Qty / Consumed Qty | Stone, Base work, POP, Water proofing: SCOPE total / Done (see below). Others: DPR totals over **all dates**, in that unit only (Planned Qty / Completed Qty columns) |
| Balance Qty | Planned − Consumed, written as a **value** (not a formula) |
| Total ManPower by Workstream | DPR **total man-days**: the sum of manpower over all dates for that floor × workstream (rounded up if a decimal was typed) |

"Common / Others" items (Staircase, Lift, De-shuttering, …) aren't in the Excel; they are in the HTML.
Base work has no schedule tab, so only its DPR columns fill.

## SCOPE tab (quantity scope) and quantity progress

The **SCOPE** tab holds the total quantity of each floor × workstream (Stone, Base work, POP by part Ceiling / Wall / Framing, Water proofing, MS Lintel) and the quantity **done before** the date in its heading ("Done before 02-Nov-26"). Rows for "All floors" are skipped. The **VENDORS** tab is never read.

**Done = SCOPE "done before" + DPR Completed Qty from that date on**, counted like this:

| Workstream | DPR rows counted |
|---|---|
| Stone | Sqft rows. **RFT** rows of skirting, patti, edge, wall stone (also cladding, niche, sill) count as **0.5 Sqft per RFT** (6-inch strip; setting `STONE_RFT_WIDTH_FT`). Groove making, fluting and cutting in RFT are **not** added; they are shown separately as "Stone finishing work (RFT)". |
| Base work | Sqft rows |
| POP | Sqft rows, by part: activity with "framing" → Framing (so "Ceiling framing" is Framing), else "ceiling" → Ceiling, else "punning / wall / putty" → Wall |
| Water proofing | Sqft rows of the coating only ("coat", "costing", "coating"); testing and protection plaster are not counted |
| MS Lintel | Not in the DPR yet (shows 0) |

Rows naming two floors ("GF to FF") are not counted. Rows not counted are listed in the chat summary.

- **Remaining** = Total − Done. **% completed** = Done ÷ Total, **never more than 100%**: if before + DPR is more than the SCOPE total, Done is capped at the total and a **PLEASE CHECK** line in the chat summary names the SCOPE row to correct. Owner: **no warning on the dashboard** itself.
- **Expected finish** (used only for the "Slow progress" action, not shown as a column) = Balance ÷ average daily output in the **last 14 days of the DPR** (output ÷ DPR working days in that window), counted forward from the last DPR date in working days (Sundays skipped). "Done" when nothing is left; "No recent work" when nothing was counted in those 14 days; "Over 1 year" when it would take more than about a year.
- **Late** (red in Excel, ⚠ in HTML) when the expected finish is after the planned date of that floor × workstream (Revised dt 2, else Revised dt 1, else Target End).

Excel: for Stone, Base work, POP (parts added together) and Water proofing, **UOM = Sqft, Planned Qty = SCOPE total, Consumed Qty = Done**. No extra columns. Other workstreams keep the DPR quantities.

HTML: a **Quantity progress** card with columns **Floor, Workstream, Planned, Completed, Remaining, % completed** (selected floor, or All floors), no notes underneath; then a **Workstream total: Planned vs Completed** card (all floors added up per workstream, with an All workstreams total row; follows the Workstream filter); and two Action needed rules (High): **Slow progress** (expected finish after the planned date; says how much per day is needed) and **No progress** (balance left, nothing counted in the last 7 days of the DPR, planned date passed).

## DPR tab

- Heading row: the row with "Workstream" and "Manpower". Columns are found by name: Date, Area / Floor, Workstream, Manpower, Planned Qty, Completed Qty, Unit.
- Rows without a date (blank rows, "DAILY TOTAL MANPOWER") are ignored.
- Floors are read like the other tabs (GF, FF, SF, TF, "First Floor", Basement, Stilt…). "All areas" rows are skipped.
- Workstreams: Civil, HVAC, Electrical, Plumber, Stone, Basework / Base work, POP, Waterproofing. **Anything else (Febricator, Tile, RCN, Granite, Painter, Window, Housekeeping…) is skipped** and listed in the chat summary.
- "-" or blank quantities are not counted. Units are tidied (sft / sq ft → Sqft, Rft → RFT, No → Nos).

## Item-level rules (used for the roll-up and for the HTML)

| Field | Rule |
|---|---|
| Target Start / End | Start / End columns of the tab |
| Revised 1 | The **first** planned date written in the review columns that differs from Target End |
| Revised 2 | The **latest** planned date in the review columns (blank if same as Revised 1) |
| Actual End | Only when the item is complete. The date written in the "completed" cell (e.g. "Completed on 14.09.2026", "29/9 completed"). Else the date of the review column where "Completed" first appears. Else the date in a "COMPLETED 26/10" remark. |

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
The same list appears in the HTML dashboard (bottom) and the chat summary.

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
