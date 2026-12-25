# HANDOFF: B9 Dashboard skill

## What it is

A claude.ai skill (`/b9 refresh`). It reads the B9 site work-schedule Google Sheet (the "database"; one tab per workstream) and rebuilds the **B9 Dashboard** Excel in the company format (`b9/assets/dashboard_template.xlsx`, the user's `b9_dashbord_format.xlsx`). It follows the same pattern as the `/comparison` skill (sales_claude_skills → `purchase-comparison/`).

## Layout

```
b9/                         ← the skill (zipped by package.sh)
  SKILL.md                  ← instructions Claude follows
  scripts/build_dashboard.py← the ONLY way the Excel is made (+ --self-test)
  reference/reading-rules.md← how the sheet is interpreted
  reference/source.json     ← the permanent database link (owner decides when it changes)
  assets/dashboard_template.xlsx
  assets/dashboard_template.html ← the interactive dashboard page (script fills in the data)
package.sh                  ← self-test + builds dist/b9.zip; ./package.sh "<new link>" changes the sheet link
dist/b9.zip                 ← the upload file (committed, sheet link built in)
tests/run_tests.sh          ← self-test, plus a real-data test if tests/private/sheet.xlsx exists
TEAM-GUIDE.md               ← for users
```

**This repository is public.** On the owner's instruction, the sheet link is committed (in `source.json` and `dist/b9.zip`) so users never have to enter it. Real site data and outputs stay out of git (`dist/*` except `b9.zip`, and `tests/private/`).

## Decisions agreed with the owner (03-Dec-2026)

| # | Question | Decision |
|---|---|---|
| 1 | One row per workstream or per item? | **Per item**, using the Substream column |
| 2 | UOM / Qty / Manpower | **Blank for now.** A manpower tab will be added to the same sheet later |
| 3 | "Base work" workstream | **Removed** |
| 4 | Revised dt 1 / 2 | **Revised 1 = first revision, Revised 2 = latest** |
| 5 | Actual End when the sheet says only "Completed" | **Use the review column's date** where "Completed" first appears |
| 6 | Staircase, Lift, De-shuttering, rooms without a floor | **"Common / Others" section** at the bottom |
| 7 | Output | **Excel download** (not written back into the Google Sheet) |
| 8 | Sheet link | **Fixed in the skill; users are never asked.** The owner will say when to change it → `./package.sh "<new link>"`, then commit and upload |

Other choices made during the build (the owner can reverse these):
- Dates on the dashboard show as `dd-mmm-yy` (01-Oct-26) instead of the template's `mm-dd-yy`, so there's no day/month confusion. This is the only change to the template's look.
- (Superseded 04-Dec) A Refresh Log sheet existed in v1; it was removed with Excel format v2.
- An item with dates but no update at all shows "No update in sheet" rather than "OVERDUE". This stops parent rows like Electrical "CONDUIT WORK" from looking overdue.
- "Overdue" is checked against the day of the refresh.

## Things learnt about the database sheet

- **The date trap:** the sheet's locale is US, but people type day-first. `02-09-2026` (2 Sep) is stored as 9 Feb and *displayed* `02-09-2026`. The script reads the displayed text day-first. In an .xlsx export it rebuilds the displayed text from each cell's number format (`cell_display_text`). Values from the Sheets API are already displayed text. Don't "fix" this by trusting the stored date values.
- Each tab has a different layout:
  - **Civil** has an explicit floor/area column.
  - **HVAC, Electrical, Plumber** carry the floor down from the first row of each block.
  - **Stone** has room headings ("GF GUEST TOILET") with FLOOR/WALL items.
  - **POP and Waterproofing** have floor headings. In Waterproofing, the first floor heading sits in the header row itself.
  - The parser handles all of these generically (`parse_tab`).
- Plumber has long merged-cell notes at the bottom. These go in as "Site note" under Common / Others.
- Known data issues the script flags on the current sheet:
  - POP Second floor Master Room: end date is before the start date.
  - Stone: "31/11/26" is not a real date.
  - Some Plumber and HVAC items are "Completed" with no date.

## How Claude gets the data on claude.ai (in SKILL.md order)

1. `--fetch <link>`: direct export download. Needs the sheet shared "anyone with link" **and** code-execution network access to docs.google.com / googleusercontent.com. **Not tested end to end** (this build environment blocks Google). It fails cleanly with `READ FAILED`.
2. Google Drive connector export → `--xlsx`. Tested here with the Drive connector's xlsx export.
3. Google Sheets connector → Claude writes `raw.json` → `--input`. Tested by converting the same data.
4. The user attaches File → Download → .xlsx → `--xlsx`.

## Testing done

- `--self-test`: 15 checks on a built-in sample covering every tab layout, plus a check of the output file. It runs inside `package.sh`.
- Real data (export of "Amit- Work Schedule - Aug 26", 03-Dec-2026):
  - 162 items, 95 completed, 54 overdue, 13 with no date or update, 6 data points flagged
  - rendered with LibreOffice; the formulas calculate
  - the `--previous` change list was checked
- The zip was unpacked into a clean folder and run through the `--xlsx` and `--input` routes.

## Interactive HTML dashboard (added 03-Dec-2026)

`--html FILE` writes a self-contained page from `assets/dashboard_template.html`. The script injects one JSON block (`write_html`) and checks it (`check_html`).
- **No external libraries:** plain HTML, CSS and JS, so it works offline and in claude.ai.
- **Contents:** one floor at a time (default Basement; floor tabs plus the Floor filter, which has no 'All' option). A Gantt timeline with Workstream | Substream | bar columns: planned box, actual/forecast bar by status, target-end diamond, dashed 'still open' to today, today line, hover for dates. Then a sortable item table and CSV export.
- **Removed on request (03-Dec, 2nd round):** KPI tiles, and the Group-by option.
- **Removed on request (03-Dec):** progress-by-floor and progress-by-workstream bars, the floor × workstream grid, most overdue, changes, and data checks (the last two still appear in the Excel Refresh Log and in the chat summary).
- **Filters:** floor, workstream, status and search. The timeline and table use the same filtered list. The earlier bar charts ignored their own dimension's filter, which looked like a bug and was fixed by removing them.
- **Colours:** status colours are fixed (green = completed, blue = in progress, red = overdue, grey = no date) and always shown with a label.
- **Themes:** light and dark both have their own colour steps, plus a theme toggle.
- **Checked:** with Playwright in light, dark and at 390px phone width. Filters work, no console errors, no horizontal scroll.

## Action needed (added 03-Dec-2026)

`build_actions()` in the script ranks one action per open item using fixed rules (see `reference/reading-rules.md`):
- **Critical:** overdue and blocked by a keyword match in the latest entry or remarks, or more than 30 days late.
- **High:** overdue, or no update after the target end.
- **Medium:** due within 7 days, or blocked with no date.
- **Low:** no date, or a sheet fix.

It feeds the HTML "Action needed" section (bottom; follows the floor, workstream and search filters, with an All-floors toggle and top 10 / show all), the Excel Refresh Log, and the chat summary. To tune it, edit `BLOCKER_WORDS` or the thresholds in `build_actions()`.

## Excel format v2 (owner's new template, 04-Dec-2026)

- `assets/dashboard_template.xlsx` is now the owner's `b9_new_format.xlsx`: 13 columns, **one row per Floor × Workstream**, with Base work back in. The Substream and Status / Activity columns are gone. The row order comes from the template (`template_rows()`).
- Roll-up (`summarize()`): start = min; end = max; Rev 1 = max of first revisions; Rev 2 = max of last revisions; Actual = latest actual if all items are completed, else "In Progress".
- DPR tab (`parse_dpr()`) gives UOM, Planned, Consumed, Balance and Manpower.

Owner's answers:

| # | Question | Answer |
|---|---|---|
| 1 | DPR period | All dates |
| 2 | Manpower | ~~Average per day~~ → changed 04-Dec to **total man-days** (sum over all dates) |
| 3 | Mixed units | Sqft, else the main unit |
| 4 | Other DPR workstreams | Skip them |
| 5 | Actual End | Only when all items are done, else "In Progress" |
| 6 | Common / Others | Not in the Excel |
| 7 | Extra sheets | **No extra sheet**: the Refresh Log was removed; Action needed and data checks live in the HTML and the chat |

Follow-up 2 (04-Dec): Rev 2 is never earlier than Rev 1 (`summarize()` lifts it to Rev 1 and lists the item via `src['_pulled_in']` in the chat summary; only Basement Civil 'Sand Filling, PCC, RCC' 12-Nov → 30-Oct on the current sheet). Manpower = total man-days.

Follow-up (04-Dec): manpower is rounded **up** (`math.ceil`); all-completed with no dates shows `Completed(Date not mentioned)`; the Actual End cell alone is filled light yellow (In Progress, FFF2CC) or light green (completed, E2EFDA). `check_output` verifies all three.

`--previous` now compares Floor × Workstream rows (newly completed, Rev 2 changed); changes are reported in chat.

Open point: the DPR uses workstream names that are skipped under answer 4: Granite / Granite Stone / Granite Team, Tile, Painter, Window, M.S. Stairs, Febricator, RCN, Housekeeping. The owner may want some mapped (e.g. Granite → Stone): edit `DPR_TO_WS`.

## SCOPE tab: quantity progress (25-Dec-2026)

The owner added a **SCOPE** tab (from DPR_LIST, status before 02-Nov-26) and a **VENDORS** tab to the sheet. Vendor names and numbers must **not** appear in any output; VENDORS is never read.

- `parse_scope()` reads SCOPE; `parse_dpr()` now also keeps each DPR row (`info["rows"]`); `classify_dpr()` decides how a row counts; `scope_progress()` → per part; `scope_rollup()` → per floor × workstream (Sqft parts added).
- Settings: `STONE_RFT_WIDTH_FT = 0.5` (owner: assume 6-inch width), `RATE_WINDOW_DAYS = 14`, `IDLE_DAYS = 7`.
- Owner's decisions: convert stone RFT only for skirting / patti / edge / wall stone; groove, fluting, cutting stay a separate "finishing work (RFT)" line; width is one setting.
- Follow-up (25-Dec): owner removed the Excel columns % Complete / Expected Finish and the notes under the HTML card. The HTML card shows only Floor, Workstream, Planned, Completed, Remaining, % completed. **Target End and Balance Qty are now written as values, not formulas**, because openpyxl saves formulas without results and the owner's viewer showed them blank; `check_output` checks E = C + D and L = J − K.
- HTML: "Quantity progress" card; `scope_actions()` adds "Slow progress" / "No progress" (High) actions.
- `is_copy_tab()`: tabs like "Copy of DPR" or "CIVIL (2)" are ignored; with several DPR tabs the one named "DPR" (else the one with most entries) is used.

Follow-up (25-Dec): done is capped at the SCOPE total (never over 100%) and the row is flagged "Fix in sheet" (Medium) in Action needed and as PLEASE CHECK in chat. Open points for the owner: First floor Base work is over 100% (2,324 done before + 535 in the DPR, TV unit / LCD area in Master bedroom) - owner to correct SCOPE row 11; First floor "wall stone work" logged in RFT may be a unit mistake; whether Granite / RCN count towards Stone / Base work; DPR rows covering two floors are not counted; the DPR stops at 01-Dec-26.

## Next steps / ideas

- Test `/b9 refresh` on claude.ai with the final sheet link and sharing settings, and confirm which data route works there.
- When the owner gives the new sheet link: `./package.sh "<link>"`, commit `source.json` and `dist/b9.zip`, and re-upload the zip.
- Grok version: `grok/` (instructions + setup); `dist/b9_grok.zip` is built by package.sh. The script finds its templates next to itself when uploaded without folders (`_asset()`).
