"""Archive support for the existing Privacy engine."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS safe_runs (
  id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, format TEXT NOT NULL,
  created TEXT NOT NULL, status TEXT NOT NULL, metadata TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS safe_replay ON safe_runs(fingerprint,format,created DESC);
"""
