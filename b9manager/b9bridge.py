# Bridge between the B9 Manager page and the B9 skill's own builder (build_dashboard.py).
# The page downloads the work-schedule sheet as .xlsx to /b9/in.xlsx and calls build().
# Every rule (dates, status, DPR, SCOPE, the fixed Excel format and its output check)
# comes from build_dashboard.py unchanged, so the page and "/b9 refresh" give the same result.
import datetime as dt
import json
import os
import build_dashboard as b

IN, OUT, HTML = "/b9/in.xlsx", "/b9/out.xlsx", "/b9/out.html"


def _d(x):
    return x.isoformat() if isinstance(x, (dt.date, dt.datetime)) else x


def _owners(src):
    """Latest non-empty 'Action Owner' per (floor, workstream) from the DPR; empty if none."""
    info = src.get("_dpr_info") or {}
    dpr_tab = next((t for t, kind, _ in src.get("_tabs_read", []) if kind == "DPR"), None)
    if not dpr_tab:
        return {}
    rows = src["tabs"][dpr_tab]
    hdr_i, col = None, None
    for i, r in enumerate(rows[:15]):
        for j, c in enumerate(r):
            if "owner" in b.clean(c).lower():
                hdr_i, col = i, j
                break
        if col is not None:
            break
    if col is None:
        return {}
    out = {}
    for r in sorted(info.get("rows", []), key=lambda x: x["d"]):
        row = rows[r["row"] - 1] if 0 < r["row"] <= len(rows) else []
        v = b.clean(row[col]) if col < len(row) else ""
        if v and not b.is_blank(v):
            out[(r["floor"], r["ws"])] = v
    return out


def build(today_iso, title, url, local_now=""):
    for f in (OUT, HTML):
        if os.path.exists(f):
            os.remove(f)
    src = b.load_xlsx(IN)
    src["title"], src["url"] = title, url
    today = dt.date.fromisoformat(today_iso)
    items, rows, problems, changes, tabs_read, errs = b.run(src, OUT, today, html_path=HTML)
    if local_now:  # the browser's Python runs on UTC: show India time in the HTML's "refreshed" line
        with open(HTML, encoding="utf-8") as fh:
            page = fh.read()
        page = page.replace('"refreshed": "%s"' % dt.datetime.now().strftime("%d-%b-%Y %H:%M"), '"refreshed": "%s"' % local_now, 1)
        with open(HTML, "w", encoding="utf-8") as fh:
            fh.write(page)
    summary = b.summary_text(src, items, problems, changes, tabs_read, OUT, errs, HTML)
    owners = _owners(src)

    its = []
    for it in items:
        if it.get("note"):
            continue
        due = it.get("due")
        late = (today - due).days if it.get("state") == "Overdue" and isinstance(due, dt.date) else None
        its.append(dict(tab=it["tab"].strip(), sheet_tab=it["tab"], row=it["row"], ws=it["workstream"],
                        floor=it.get("floor") or b.OTHERS, area=it.get("area") or "", item=it["item"],
                        state=it.get("state"), due=_d(due), start=_d(it.get("start_d")),
                        end=_d(it.get("end_d")), actual=_d(it.get("actual")), late=late,
                        latest=it.get("latest_text") or "", remarks=it.get("remarks_text") or "",
                        owner=owners.get((it.get("floor") or b.OTHERS, it["workstream"]), "")))
    acts = [dict(a, owner=owners.get((a["floor"], a["ws"]), "")) for a in src.get("_actions", [])]
    qty = [dict(floor=k[0], ws=k[1], planned=v["total"], done=v["done"], balance=v["balance"],
                pct=v["pct"], finish=v["finish"], over=v.get("over", 0))
           for k, v in (src.get("_scope_rollup") or {}).items()]
    di = src.get("_dpr_info") or {}
    ds = di.get("dates") or []
    return json.dumps(dict(
        ok=not errs, errs=errs, summary=summary, today=today_iso,
        items=its, actions=acts, qty=qty,
        dpr=dict(entries=di.get("entries", 0), first=_d(min(ds)) if ds else None, last=_d(max(ds)) if ds else None),
        tabs=[dict(tab=t, kind=k, n=n) for t, k, n in tabs_read],
        problems=[dict(tab=t, row=r, text=x) for t, r, x in problems][:60],
        floors=b.FLOORS + [b.OTHERS], workstreams=b.WORKSTREAMS,
    ), default=str)


def preview(max_rows=22):
    """First rows of the built Excel (Dash Board sheet) with cell colours, for the page's preview card."""
    import openpyxl
    wb = openpyxl.load_workbook(OUT)
    ws = wb[b.DASH_SHEET] if b.DASH_SHEET in wb.sheetnames else wb.active
    out = []
    for r in ws.iter_rows(min_row=1, max_row=min(ws.max_row, max_rows), max_col=13):
        row = []
        for c in r:
            v = c.value
            if isinstance(v, (dt.date, dt.datetime)):
                v = v.strftime("%d-%b-%y")
            elif isinstance(v, float):
                v = ("%.0f" % v) if v == int(v) else ("%.1f" % v)
            fill = None
            try:
                if c.fill and c.fill.fill_type == "solid":
                    rgb = c.fill.fgColor.rgb
                    if isinstance(rgb, str) and len(rgb) >= 6 and rgb[-6:] not in ("FFFFFF", "000000"):
                        fill = "#" + rgb[-6:]
            except Exception:
                fill = None
            row.append([("" if v is None else str(v))[:40], fill, bool(c.font and c.font.bold)])
        out.append(row)
    widths = [ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width or 9 for i in range(1, 14)]
    return json.dumps(dict(rows=out, widths=widths, sheet=ws.title, total_rows=ws.max_row))
