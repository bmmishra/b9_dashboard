# B9 Manager (claude.ai artifact page)

One chat page that runs five bots (Read Schedule, Progress, Dashboard, Alert, Update).
The left panel shows live previews of the two `/b9 refresh` outputs (Excel and HTML);
a click opens each in a new tab, and **Refresh** rebuilds both from the Amit sheet.

The page runs the skill's own `b9/scripts/build_dashboard.py` in the browser (Pyodide),
so the Excel and HTML have exactly the same format and rules as `/b9 refresh`.

Files served with the page: `index.html`, `app.js`, `view.html`, `b9bridge.py`, plus copies of
`b9/scripts/build_dashboard.py`, `b9/assets/dashboard_template.xlsx`, `b9/assets/dashboard_template.html`
the Pyodide 0.29.5 runtime files under `py/` (from the npm package; claude.ai pages may not fetch them from a CDN) and the pure-Python wheels `openpyxl-3.1.5` and `et_xmlfile-2.0.0` (MIT, from PyPI).

`window.CFG` in `index.html` sets the mode (TEST or LIVE), the source sheet (read only),
the sheet the Update bot and Activity Log write to, and the Drive folder.

Test: `S=<dir with b9m/ and pyo/package (npm pyodide@0.29.5)> node tests/page_test.js`
(uses fake connectors; needs a private sheet export in tests/private/).

## Pages
- TEST: https://claude.ai/artifact/HhoC31dh4YeyP1TbNFtFo1 (`index.html`; Update bot and Activity Log write to the TEST copy of the sheet)
- LIVE: https://claude.ai/artifact/KPs2j2gdkGqj43WQqeCLQp (`live.html` served as index.html; reads the Amit sheet only,
  saves dashboards to B9_project › Dashboards; Update bot off, no Activity Log, no Google Sheets access declared)
