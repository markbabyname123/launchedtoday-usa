-- LaunchedToday USA accounts, billing, saved searches, alerts, API keys.
-- Email bodies are stored in outbox only; sending stays off until EMAIL_SENDING_ENABLED is true.
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  pw TEXT NOT NULL,
  salt TEXT NOT NULL,
  email_verified INTEGER DEFAULT 0,
  is_admin INTEGER DEFAULT 0,
  trial_ends_at TEXT,
  stripe_customer_id TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS tokens(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  purpose TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  used INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  to_email TEXT,
  subject TEXT,
  body TEXT,
  status TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS rate_limits(
  k TEXT PRIMARY KEY,
  n INTEGER,
  window_start INTEGER
);
CREATE TABLE IF NOT EXISTS subscriptions(
  id TEXT PRIMARY KEY,
  user_id INTEGER,
  customer_id TEXT,
  plan TEXT,
  interval TEXT,
  status TEXT,
  current_period_end TEXT,
  cancel_at_period_end INTEGER DEFAULT 0,
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_subs_user ON subscriptions(user_id);
CREATE TABLE IF NOT EXISTS stripe_events(
  id TEXT PRIMARY KEY,
  type TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS saved_searches(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  name TEXT NOT NULL,
  query TEXT,
  industry TEXT,
  state TEXT,
  kind TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_saved_user ON saved_searches(user_id);
CREATE TABLE IF NOT EXISTS alert_prefs(
  user_id INTEGER PRIMARY KEY,
  industries TEXT,
  states TEXT,
  keywords TEXT,
  frequency TEXT DEFAULT 'daily',
  enabled INTEGER DEFAULT 1,
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS api_keys(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  token_hash TEXT UNIQUE NOT NULL,
  prefix TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now')),
  last_used_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_apikey_user ON api_keys(user_id);
CREATE TABLE IF NOT EXISTS api_usage(
  user_id INTEGER NOT NULL,
  day TEXT NOT NULL,
  n INTEGER DEFAULT 0,
  PRIMARY KEY (user_id, day)
);

CREATE TABLE IF NOT EXISTS inv_data(
  k INTEGER PRIMARY KEY,
  data TEXT NOT NULL
);
-- Investor Database plans are billed in Stripe LIVE mode; the live customer is kept apart from the TEST customer above.
-- (Applied to the live database with: ALTER TABLE users ADD COLUMN stripe_live_customer_id TEXT;)

CREATE TABLE IF NOT EXISTS newsletter_signups(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  source TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  unsub_token TEXT,
  unsub_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_newsletter_unsub_token ON newsletter_signups(unsub_token);
-- Pending / email-only accounts (hero "Get the daily list free") set a password later:
-- ALTER TABLE users ADD COLUMN password_pending INTEGER NOT NULL DEFAULT 0;
