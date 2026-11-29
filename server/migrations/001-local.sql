PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS principals(id TEXT PRIMARY KEY, issuer TEXT NOT NULL, subject TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('ADMIN','VIP','GUEST')), display_name TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('active','revoked')), UNIQUE(issuer,subject));
CREATE TABLE IF NOT EXISTS credentials(principal_id TEXT PRIMARY KEY REFERENCES principals(id), login TEXT COLLATE BINARY UNIQUE NOT NULL, password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trials(principal_id TEXT PRIMARY KEY REFERENCES principals(id), started_at INTEGER NOT NULL, expires_at INTEGER NOT NULL CHECK(expires_at=started_at+3600000), policy_version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY, principal_id TEXT NOT NULL REFERENCES principals(id), issued_at INTEGER NOT NULL, idle_expires_at INTEGER NOT NULL, absolute_expires_at INTEGER NOT NULL, revoked_at INTEGER, CHECK(idle_expires_at<=absolute_expires_at));
CREATE INDEX IF NOT EXISTS sessions_principal ON sessions(principal_id);
CREATE TABLE IF NOT EXISTS bootstrap(digest TEXT PRIMARY KEY, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rate_limits(bucket TEXT PRIMARY KEY, window_start INTEGER NOT NULL, count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS clock_guard(id INTEGER PRIMARY KEY CHECK(id=1), highwater INTEGER NOT NULL);
INSERT OR IGNORE INTO clock_guard VALUES(1,0);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at INTEGER NOT NULL, event TEXT NOT NULL, principal_id TEXT, reason TEXT);

-- A reset is a future explicit policy migration, not an accidental update/delete.
CREATE TRIGGER IF NOT EXISTS trials_no_update BEFORE UPDATE ON trials BEGIN SELECT RAISE(ABORT,'trial immutable'); END;
CREATE TRIGGER IF NOT EXISTS trials_no_delete BEFORE DELETE ON trials BEGIN SELECT RAISE(ABORT,'trial immutable'); END;

-- Identity mapping cannot be silently promoted by editing a principal row.
CREATE TRIGGER IF NOT EXISTS principals_identity_immutable BEFORE UPDATE OF id,issuer,subject,role ON principals BEGIN SELECT RAISE(ABORT,'identity mapping immutable'); END;
