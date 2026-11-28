CREATE TABLE IF NOT EXISTS departments (
  id           TEXT PRIMARY KEY,
  name         TEXT NOT NULL UNIQUE COLLATE NOCASE,
  budget_cents INTEGER NOT NULL CHECK (budget_cents >= 0),
  created_at   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS expenses (
  id         TEXT PRIMARY KEY,
  dept_id    TEXT NOT NULL REFERENCES departments(id) ON DELETE CASCADE,
  cents      INTEGER NOT NULL CHECK (cents > 0),
  date       TEXT NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS expenses_dept ON expenses(dept_id);
