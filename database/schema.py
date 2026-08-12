"""数据库schema和初始化"""
import sqlite3
import os
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    trade_time TEXT,
    variety TEXT NOT NULL,
    contract_code TEXT,
    strike_type TEXT,
    direction TEXT NOT NULL,
    entry_premium REAL NOT NULL,
    exit_premium REAL,
    quantity INTEGER DEFAULT 1,
    pnl REAL,
    entry_reason TEXT,
    emotion_score INTEGER CHECK(emotion_score BETWEEN 1 AND 5),
    followed_task INTEGER DEFAULT 0,
    screenshot_path TEXT,
    source TEXT DEFAULT 'manual',
    status TEXT DEFAULT 'open',
    notes TEXT
);

CREATE TABLE IF NOT EXISTS reflections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id INTEGER NOT NULL,
    question_number INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (trade_id) REFERENCES trades(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_number INTEGER NOT NULL,
    phase INTEGER NOT NULL,
    description TEXT,
    variety TEXT,
    strike_type TEXT,
    max_premium REAL,
    min_trades INTEGER DEFAULT 5,
    start_date TEXT,
    end_date TEXT,
    status TEXT DEFAULT 'active',
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS weekly_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_number INTEGER NOT NULL,
    year INTEGER NOT NULL,
    raw_stats TEXT,
    ai_report TEXT,
    key_insights TEXT,
    suggestions TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS convergence_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_name TEXT NOT NULL,
    rule_description TEXT,
    phase INTEGER,
    win_rate REAL,
    pnl_ratio REAL,
    total_trades INTEGER DEFAULT 0,
    status TEXT DEFAULT 'active'
);

CREATE INDEX IF NOT EXISTS idx_trades_time ON trades(trade_time);
CREATE INDEX IF NOT EXISTS idx_trades_variety ON trades(variety);
CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status);
CREATE INDEX IF NOT EXISTS idx_reflections_trade ON reflections(trade_id);
CREATE INDEX IF NOT EXISTS idx_weekly_reports_week ON weekly_reports(week_number, year);
"""

def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db() -> None:
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print(f"数据库已初始化: {DB_PATH}")
