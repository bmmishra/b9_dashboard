# B9_Dashboard

A claude.ai skill: type **`/b9 refresh`** to rebuild the B9 site progress dashboard (Excel, fixed company format) from the latest B9 work-schedule Google Sheet.

- Users: see [TEAM-GUIDE.md](TEAM-GUIDE.md)
- Maintainers: see [HANDOFF.md](HANDOFF.md)

## Download

**[dist/b9.zip](dist/b9.zip)**: upload it at claude.ai → Settings → Capabilities → Skills.
The B9 sheet link is built in (`b9/reference/source.json`), so users never have to give it.

To change the sheet link later and rebuild the zip:

```bash
./package.sh "https://docs.google.com/spreadsheets/d/<new sheet id>/edit"
```

Then commit `b9/reference/source.json` and `dist/b9.zip`, and upload the new zip.
