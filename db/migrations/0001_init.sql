-- House finder notes database (Cloudflare D1, #111).
-- Two tables on purpose: Chris's own calls and Claude's take never share a
-- row, so an agent writing classifications can't overwrite a human decision.

CREATE TABLE IF NOT EXISTS my_notes (
  span       TEXT PRIMARY KEY,               -- VCGI SPAN, same key as data.json
  status     TEXT NOT NULL DEFAULT ''
             CHECK (status IN ('', 'interested', 'maybe', 'rejected', 'visited')),
  notes      TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL                   -- ISO 8601, UTC
);

CREATE TABLE IF NOT EXISTS claude_takes (
  span       TEXT PRIMARY KEY,
  class      TEXT NOT NULL CHECK (class IN ('fit', 'maybe', 'no')),
  reason     TEXT NOT NULL DEFAULT '',
  source     TEXT NOT NULL DEFAULT '',       -- free text: who/what wrote it, e.g. "claude 2026-12-17"
  updated_at TEXT NOT NULL
);
