-- Migration: 001_initial_schema.sql
-- Last War Private Server - Initial Database Schema

BEGIN TRANSACTION;

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    device_id TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP,
    login_count INTEGER DEFAULT 0,
    banned INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    name TEXT UNIQUE NOT NULL,
    level INTEGER DEFAULT 1,
    exp INTEGER DEFAULT 0,
    vip_level INTEGER DEFAULT 0,
    power INTEGER DEFAULT 0,
    state TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_tick_processed INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS player_resources (
    player_id INTEGER PRIMARY KEY REFERENCES players(id),
    wood INTEGER DEFAULT 100000,
    food INTEGER DEFAULT 100000,
    iron INTEGER DEFAULT 100000,
    gold INTEGER DEFAULT 10000,
    gems INTEGER DEFAULT 1000,
    last_update INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS city_buildings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    building_type TEXT NOT NULL,
    level INTEGER DEFAULT 1,
    position_x INTEGER DEFAULT 0,
    position_y INTEGER DEFAULT 0,
    position_z INTEGER DEFAULT 0,
    state TEXT DEFAULT 'completed',
    start_time INTEGER,
    finish_time INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS heroes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    template_id INTEGER NOT NULL,
    level INTEGER DEFAULT 1,
    exp INTEGER DEFAULT 0,
    star INTEGER DEFAULT 1,
    skill_points INTEGER DEFAULT 0,
    state TEXT DEFAULT 'idle',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(player_id, template_id)
);

CREATE TABLE IF NOT EXISTS marches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    march_type TEXT NOT NULL,
    start_x INTEGER DEFAULT 0,
    start_y INTEGER DEFAULT 0,
    target_x INTEGER DEFAULT 0,
    target_y INTEGER DEFAULT 0,
    target_type TEXT,
    target_id INTEGER,
    troops TEXT DEFAULT '{}',
    heroes TEXT DEFAULT '[]',
    state TEXT DEFAULT 'marching',
    start_time INTEGER,
    arrive_time INTEGER,
    return_time INTEGER,
    loot TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alliances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    tag TEXT,
    leader_id INTEGER REFERENCES players(id),
    level INTEGER DEFAULT 1,
    member_count INTEGER DEFAULT 1,
    max_members INTEGER DEFAULT 30,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alliance_members (
    alliance_id INTEGER NOT NULL REFERENCES alliances(id),
    player_id INTEGER NOT NULL REFERENCES players(id),
    role TEXT DEFAULT 'member',
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (alliance_id, player_id)
);

CREATE TABLE IF NOT EXISTS persistent_sessions (
    token TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    player_id INTEGER NOT NULL REFERENCES players(id),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    ip_address TEXT
);

CREATE TABLE IF NOT EXISTS processed_commands (
    player_id INTEGER NOT NULL,
    command_id TEXT NOT NULL,
    result_hash TEXT,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (player_id, command_id)
);

CREATE TABLE IF NOT EXISTS shop_items (
    item_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    cost_currency TEXT NOT NULL,
    cost_amount INTEGER NOT NULL,
    reward_type TEXT NOT NULL,
    reward_data TEXT NOT NULL,
    limit_per_player INTEGER DEFAULT 0,
    limit_per_day INTEGER DEFAULT 0,
    active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS shop_purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER NOT NULL REFERENCES players(id),
    item_id TEXT NOT NULL,
    cost_currency TEXT,
    cost_amount INTEGER,
    command_id TEXT,
    purchase_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_id INTEGER,
    action TEXT NOT NULL,
    details TEXT,
    command_id TEXT,
    ip_address TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_buildings_player ON city_buildings(player_id);
CREATE INDEX IF NOT EXISTS idx_heroes_player ON heroes(player_id);
CREATE INDEX IF NOT EXISTS idx_marches_player ON marches(player_id);
CREATE INDEX IF NOT EXISTS idx_processed_cmds ON processed_commands(player_id, command_id);
CREATE INDEX IF NOT EXISTS idx_purchases_player ON shop_purchases(player_id);
CREATE INDEX IF NOT EXISTS idx_audit_player ON audit_log(player_id);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_log(created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_player ON persistent_sessions(player_id);

COMMIT;
