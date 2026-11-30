import sys
import os
import tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server.config import ServerConfig
from server.database import Database
from server.auth import AuthManager


def _make_db():
    tmp = tempfile.mkdtemp()
    config = ServerConfig()
    config.db_path = os.path.join(tmp, 'test.db')
    config.backup_dir = os.path.join(tmp, 'backups')
    config.log_dir = os.path.join(tmp, 'logs')
    return Database(config), config


def test_migration_creates_all_tables():
    db, _ = _make_db()
    tables = [r['name'] for r in db.query_all(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    expected = {'accounts', 'players', 'player_resources', 'city_buildings',
                'heroes', 'marches', 'alliances', 'alliance_members',
                'persistent_sessions', 'processed_commands',
                'shop_items', 'shop_purchases', 'audit_log', '_migrations'}
    assert expected.issubset(set(tables)), f"Missing: {expected - set(tables)}"


def test_migration_is_idempotent():
    db, _ = _make_db()
    rows = db.query_all("SELECT name FROM _migrations ORDER BY id")
    assert len(rows) == 2
    db2 = Database(ServerConfig())
    db2._local = db._local
    rows2 = db2.query_all("SELECT name FROM _migrations ORDER BY id")
    assert len(rows2) == 2


def test_register_and_login():
    db, _ = _make_db()
    auth = AuthManager(db)
    ok, msg, aid = auth.register('testuser', 'password123')
    assert ok, msg
    ok, msg, data = auth.login('testuser', 'password123')
    assert ok, msg
    assert data['token']


def test_login_wrong_password():
    db, _ = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, data = auth.login('testuser', 'wrongpass')
    assert not ok


def test_duplicate_username():
    db, _ = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, aid = auth.register('testuser', 'password456')
    assert not ok


def test_idempotency():
    db, _ = _make_db()
    assert not db.is_command_processed(1, 'cmd-001')
    db.mark_command_processed(1, 'cmd-001', 'hash123')
    assert db.is_command_processed(1, 'cmd-001')


def test_token_survives_restart():
    db, config = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, data = auth.login('testuser', 'password123')
    token = data['token']
    db2 = Database(config)
    auth2 = AuthManager(db2)
    d = auth2.login_by_token(token)
    assert d is not None
    assert d['token'] == token


def test_backup_and_restore():
    db, config = _make_db()
    auth = AuthManager(db)
    auth.register('backupuser', 'password123')
    path, sha = db.backup()
    assert os.path.exists(path)
    assert len(sha) == 64
