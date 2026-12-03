# B9_Dashboard

A claude.ai skill: type **`/b9 refresh`** to rebuild the B9 site progress dashboard (Excel, fixed company format) from the latest B9 work-schedule Google Sheet.

- Users: see [TEAM-GUIDE.md](TEAM-GUIDE.md)
- Maintainers: see [HANDOFF.md](HANDOFF.md)

## Download

**[dist/b9.zip](dist/b9.zip)**: upload it at claude.ai → Settings → Capabilities → Skills.
This zip has no sheet link inside. On the first `/b9 refresh`, Claude asks for the link of the B9 Google Sheet.

To rebuild it (and, optionally, a private copy with the link built in):

```bash
./package.sh "https://docs.google.com/spreadsheets/d/<sheet id>/edit"
```

This produces `dist/b9.zip` (no link; committed) and `dist/private/b9-with-link.zip` (link inside; never committed).
