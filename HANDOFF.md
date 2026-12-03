# HANDOFF: B9 Dashboard skill

## What it is

A claude.ai skill (`/b9 refresh`). It reads the B9 site work-schedule Google Sheet (the "database"; one tab per workstream) and rebuilds the **B9 Dashboard** Excel in the company format (`b9/assets/dashboard_template.xlsx`, the user's `b9_dashbord_format.xlsx`). It follows the same pattern as the `/comparison` skill (sales_claude_skills → `purchase-comparison/`).

## Layout

```
b9/                         ← the skill (zipped by package.sh)
  SKILL.md                  ← instructions Claude follows
  scripts/build_dashboard.py← the ONLY way the Excel is made (+ --self-test)
  reference/reading-rules.md← how the sheet is interpreted
  reference/source.json     ← database link (placeholder in git; real link only in the zip)
  assets/dashboard_template.xlsx
package.sh                  ← self-test + builds dist/b9.zip (no link, committed)
                              and dist/private/b9-with-link.zip (./package.sh "<sheet link>", git-ignored)
tests/run_tests.sh          ← self-test, plus a real-data test if tests/private/sheet.xlsx exists
TEAM-GUIDE.md               ← for users
```

**This repository is public.** Only `dist/b9.zip` (built with no sheet link) is committed; everything else in `dist/` and `tests/private/` is git-ignored. Don't commit the sheet link or real site data.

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
| 8 | Sheet link | Same link for testing; **it will change** when handed to users → `./package.sh "<new link>"` |

Other choices made during the build (the owner can reverse these):
- Dates on the dashboard show as `dd-mmm-yy` (01-Oct-26) instead of the template's `mm-dd-yy`, so there's no day/month confusion. This is the only change to the template's look.
- A second sheet, **Refresh Log**, was added (totals, changes, points to check). The Dash Board sheet itself keeps the template's 15 columns exactly.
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

## Next steps / ideas

- **Manpower tab:** once it's added, extend `parse_tab`/`run` to read it and fill column O (and UOM/Qty if provided). Ask the owner for its columns.
- Test `/b9 refresh` on claude.ai with the final sheet link and sharing settings, and confirm which data route works there.
- Rebuild with the users' sheet link: `./package.sh "<link>"`. Then either upload `dist/private/b9-with-link.zip`, or upload `dist/b9.zip` and paste the link on the first refresh.
