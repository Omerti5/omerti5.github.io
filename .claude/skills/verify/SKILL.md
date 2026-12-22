---
name: verify
description: Use after changing any HTML, image or link in this site, before commit/push - checks HTML syntax, internal paths, JSON-LD and OG tags.
---

Run from the repo root:

    python .claude/skills/verify/verify.py

Exit code 0 means clean. On failure fix every listed line and run again; do not commit while it fails.
The check is offline: external links and how the page looks are not verified.
WARN lines (OG tags on the two CeTan tool pages) do not block; leave those pages alone unless asked.
