CREATE TABLE IF NOT EXISTS comments (
  receipt TEXT PRIMARY KEY,
  submitted TEXT NOT NULL,
  reviewer TEXT NOT NULL,
  target TEXT NOT NULL,
  note TEXT NOT NULL,
  parent TEXT REFERENCES comments(receipt)
);
CREATE INDEX IF NOT EXISTS thread_order ON comments(parent,submitted);
