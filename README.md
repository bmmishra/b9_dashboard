# B9_Dashboard

A claude.ai skill: type **`/b9 refresh`** to rebuild the B9 site progress dashboard (Excel, fixed company format) from the latest B9 work-schedule Google Sheet.

- Users: see [TEAM-GUIDE.md](TEAM-GUIDE.md)
- Maintainers: see [HANDOFF.md](HANDOFF.md)

To build the upload file:

```bash
./package.sh "https://docs.google.com/spreadsheets/d/<sheet id>/edit"
```

Then upload `dist/b9.zip` at claude.ai → Settings → Capabilities → Skills.
