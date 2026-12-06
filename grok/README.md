# Running the B9 Dashboard in Grok

Grok has no "skills" package like claude.ai, so the same agent is set up as a **Grok Project**:
custom instructions plus uploaded files. The Python script does all the work, exactly as on claude.ai,
so the Excel format stays the same.

## Setup (once)

1. Run `./package.sh` (or download `dist/b9_grok.zip` from GitHub) and unzip `b9_grok.zip`.
2. On grok.com, create a **Project** called "B9 Dashboard".
3. Paste the whole of `GROK-INSTRUCTIONS.txt` into the project's **instructions**.
4. Upload these files to the project:
   - `build_dashboard.py`
   - `dashboard_template.xlsx`
   - `dashboard_template.html`
   - `reading-rules.md`
5. Optional: connect Google Drive in Grok with an account that can open the B9 sheet.

## First test (do this before giving it to the team)

Write "Make the latest B9 dashboard", attach the sheet downloaded as .xlsx, and check:
- Grok **ran** the script (its answer mentions "OUTPUT CHECK PASSED"),
- you get a downloadable `.xlsx` and `.html`,
- the Excel matches the one from claude.ai.

If Grok writes its own table or says it can't run the script or return files, the Grok version is
not reliable for this job. Keep using claude.ai, or run the script yourself:
`python3 build_dashboard.py --xlsx sheet.xlsx --output out.xlsx --html out.html`.

## Changing the sheet link

Edit the link at the top of `GROK-INSTRUCTIONS.txt` and paste the instructions again.
