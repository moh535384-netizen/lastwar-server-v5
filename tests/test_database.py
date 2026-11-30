"""Integration tests: register → player → login → token → restart → init,
duplicate cmdId, resource persistence, build/upgrade, backup/restore.
"""
import sys
import os
import tempfile
import asyncio
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server.config import ServerConfig
from server.database import Database
from server.auth import AuthManager
from sfs.types import SFSObject
from sfs.encoder import SFSEncoder


def _make_db():
    tmp = tempfile.mkdtemp()
    config = ServerConfig()
    config.db_path = os.path.join(tmp, 'test.db')
    config.backup_dir = os.path.join(tmp, 'backups')
    config.log_dir = os.path.join(tmp, 'logs')
    return Database(config), config


def _make_session(player_id):
    """Create a minimal mock session for handler tests."""
    class MockSession:
        def __init__(self, pid):
            self.player_id = pid
            self.session_id = 1
            self.authenticated = True
            self.sent = []

        async def send(self, data):
            self.sent.append(data)

        def check_rate(self):
            return True

    return MockSession(player_id)


# ===== Migration tests =====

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
    db, config = _make_db()
    rows = db.query_all("SELECT name FROM _migrations ORDER BY id")
    assert len(rows) == 2
    db2 = Database(config)
    rows2 = db2.query_all("SELECT name FROM _migrations ORDER BY id")
    assert len(rows2) == 2


# ===== Registration flow =====

def test_register_creates_full_player_profile():
    """register() must create account + player + resources + buildings + heroes."""
    db, _ = _make_db()
    auth = AuthManager(db)
    ok, msg, player_id = auth.register('testuser', 'password123', 'TestPlayer')
    assert ok, f"Register failed: {msg}"
    assert player_id is not None

    acc = db.query_one("SELECT * FROM accounts WHERE username='testuser'")
    assert acc is not None

    # FIX: players table has 'name' column, not 'username'
    player = db.query_one("SELECT * FROM players WHERE id=?", (player_id,))
    assert player is not None
    assert player['name'] == 'TestPlayer'
    assert player['level'] == 1

    res = db.query_one("SELECT * FROM player_resources WHERE player_id=?", (player_id,))
    assert res is not None
    assert res['wood'] == 100000
    assert res['food'] == 100000
    assert res['iron'] == 100000
    assert res['gold'] == 10000
    assert res['gems'] == 1000

    buildings = db.query_all("SELECT * FROM city_buildings WHERE player_id=?", (player_id,))
    assert len(buildings) == 7
    building_types = [b['building_type'] for b in buildings]
    assert 'hq' in building_types
    assert building_types.count('farm') == 2
    assert building_types.count('sawmill') == 2
    assert building_types.count('ironmine') == 1
    assert building_types.count('wall') == 1

    heroes = db.query_all("SELECT * FROM heroes WHERE player_id=?", (player_id,))
    assert len(heroes) == 3


def test_register_and_login():
    """login must find player profile created by register."""
    db, _ = _make_db()
    auth = AuthManager(db)
    ok, msg, player_id = auth.register('testuser', 'password123')
    assert ok, msg
    ok, msg, data = auth.login('testuser', 'password123')
    assert ok, f"Login failed: {msg}"
    assert data['token']
    assert data['player_id'] == player_id
    assert data['account_id'] is not None


def test_login_wrong_password():
    db, _ = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, data = auth.login('testuser', 'wrongpass')
    assert not ok
    assert "Invalid credentials" in msg


def test_duplicate_username():
    db, _ = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, aid = auth.register('testuser', 'password456')
    assert not ok
    assert "exists" in msg


def test_duplicate_player_name():
    db, _ = _make_db()
    auth = AuthManager(db)
    auth.register('user1', 'pass123', 'MyPlayer')
    ok, msg, pid = auth.register('user2', 'pass456', 'MyPlayer')
    assert not ok
    assert "exists" in msg


# ===== Token + restart persistence =====

def test_token_survives_restart():
    """token must work after server restart (reads SQLite, not memory)."""
    db, config = _make_db()
    auth = AuthManager(db)
    auth.register('testuser', 'password123')
    ok, msg, data = auth.login('testuser', 'password123')
    token = data['token']
    player_id = data['player_id']

    # Simulate server restart
    db2 = Database(config)
    auth2 = AuthManager(db2)

    d = auth2.login_by_token(token)
    assert d is not None, "Token should survive restart"
    assert d['token'] == token
    assert d['player_id'] == player_id


def test_full_cycle_register_login_token_restart_init():
    """Full acceptance test: register → login → token → restart → login_by_token → verify init data."""
    db, config = _make_db()
    auth = AuthManager(db)

    ok, msg, player_id = auth.register('cycleuser', 'cyclepass', 'CyclePlayer')
    assert ok, f"Register failed: {msg}"

    ok, msg, data = auth.login('cycleuser', 'cyclepass')
    assert ok, f"Login failed: {msg}"
    token = data['token']

    d = auth.login_by_token(token)
    assert d is not None
    assert d['player_id'] == player_id

    # Simulate server restart
    db2 = Database(config)
    auth2 = AuthManager(db2)

    d2 = auth2.login_by_token(token)
    assert d2 is not None, "Token lost after restart"
    assert d2['player_id'] == player_id

    player = db2.query_one("SELECT * FROM players WHERE id=?", (player_id,))
    assert player is not None
    assert player['name'] == 'CyclePlayer'

    res = db2.query_one("SELECT * FROM player_resources WHERE player_id=?", (player_id,))
    assert res is not None
    assert res['wood'] == 100000

    buildings = db2.query_all("SELECT * FROM city_buildings WHERE player_id=?", (player_id,))
    assert len(buildings) == 7

    heroes = db2.query_all("SELECT * FROM heroes WHERE player_id=?", (player_id,))
    assert len(heroes) == 3

    audit = db2.query_all("SELECT * FROM audit_log WHERE player_id=?", (player_id,))
    assert len(audit) >= 1
    assert any(a['action'] == 'register' for a in audit)


# ===== Idempotency =====

def test_idempotency_blocks_duplicate_command():
    db, _ = _make_db()
    assert not db.is_command_processed(1, 'cmd-001')
    db.mark_command_processed(1, 'cmd-001', 'hash123')
    assert db.is_command_processed(1, 'cmd-001')
    db.mark_command_processed(1, 'cmd-001', 'hash456')
    rows = db.query_all("SELECT * FROM processed_commands WHERE player_id=1 AND command_id='cmd-001'")
    assert len(rows) == 1


def test_idempotency_different_players():
    db, _ = _make_db()
    db.mark_command_processed(1, 'cmd-shared')
    db.mark_command_processed(2, 'cmd-shared')
    assert db.is_command_processed(1, 'cmd-shared')
    assert db.is_command_processed(2, 'cmd-shared')


# ===== Resource persistence =====

def test_resource_persistence():
    db, config = _make_db()
    auth = AuthManager(db)
    ok, msg, pid = auth.register('resuser', 'respass')
    assert ok

    db.execute("UPDATE player_resources SET wood=500000, food=300000 WHERE player_id=?", (pid,))

    db2 = Database(config)
    res = db2.query_one("SELECT * FROM player_resources WHERE player_id=?", (pid,))
    assert res['wood'] == 500000
    assert res['food'] == 300000
    assert res['iron'] == 100000


# ===== Build + upgrade integration =====

def test_build_and_upgrade():
    db, config = _make_db()
    auth = AuthManager(db)
    ok, msg, pid = auth.register('builduser', 'buildpass')
    assert ok

    from server.handlers.city_handler import CityHandler
    import logging
    logger = logging.getLogger('test')
    logger.setLevel(logging.WARNING)
    enc = SFSEncoder()
    handler = CityHandler(db, enc, logger, None)
    session = _make_session(pid)

    params = SFSObject()
    params.put_utf_string('c', 'build')
    params.put_utf_string('type', 'farm')
    params.put_int('x', 40)
    params.put_int('y', 0)
    params.put_int('z', 0)
    params.put_utf_string('cmdId', 'build-farm-1')

    asyncio.get_event_loop().run_until_complete(handler.handle_build(session, params))

    buildings = db.query_all("SELECT * FROM city_buildings WHERE player_id=?", (pid,))
    assert len(buildings) == 8
    new_farm = db.query_one("SELECT * FROM city_buildings WHERE player_id=? AND position_x=40", (pid,))
    assert new_farm is not None
    assert new_farm['building_type'] == 'farm'
    assert new_farm['state'] == 'building'

    res = db.query_one("SELECT * FROM player_resources WHERE player_id=?", (pid,))
    assert res['wood'] == 100000 - 300
    assert res['iron'] == 100000 - 100

    # Duplicate cmdId blocked
    session2 = _make_session(pid)
    asyncio.get_event_loop().run_until_complete(handler.handle_build(session2, params))
    buildings = db.query_all("SELECT * FROM city_buildings WHERE player_id=?", (pid,))
    assert len(buildings) == 8, "Duplicate cmdId should not create second building"


def test_position_collision():
    db, _ = _make_db()
    auth = AuthManager(db)
    ok, msg, pid = auth.register('coluser', 'colpass')
    assert ok

    from server.handlers.city_handler import CityHandler
    import logging
    logger = logging.getLogger('test')
    logger.setLevel(logging.WARNING)
    enc = SFSEncoder()
    handler = CityHandler(db, enc, logger, None)
    session = _make_session(pid)

    params = SFSObject()
    params.put_utf_string('c', 'build')
    params.put_utf_string('type', 'farm')
    params.put_int('x', 0)
    params.put_int('y', 0)
    params.put_int('z', 0)
    params.put_utf_string('cmdId', 'build-collision')

    asyncio.get_event_loop().run_until_complete(handler.handle_build(session, params))

    buildings = db.query_all(
        "SELECT * FROM city_buildings WHERE player_id=? AND position_x=0 AND position_y=0", (pid,))
    assert len(buildings) == 1, "Should not build on occupied position"


# ===== Backup / restore =====

def test_backup_and_restore():
    db, config = _make_db()
    auth = AuthManager(db)
    # FIX: use player_id directly, not WHERE username= (players has 'name', not 'username')
    ok, msg, player_id = auth.register('backupuser', 'backuppass')
    assert ok

    path, sha = db.backup()
    assert os.path.exists(path)
    assert len(sha) == 64
    assert os.path.exists(path + '.sha256')

    # Modify data using player_id
    db.execute("UPDATE player_resources SET wood=999 WHERE player_id=?", (player_id,))

    ok = db.restore(path)
    assert ok

    # FIX: query using player_id, not username
    res = db.query_one("SELECT wood FROM player_resources WHERE player_id=?", (player_id,))
    assert res['wood'] == 100000


def test_backup_corrupted_sha_fails():
    db, config = _make_db()
    auth = AuthManager(db)
    auth.register('corruptuser', 'corruptpass')

    path, sha = db.backup()

    with open(path + '.sha256', 'w') as f:
        f.write("0000000000000000000000000000000000000000000000000000000000000000  bogus.db\n")

    ok = db.restore(path)
    assert not ok, "Corrupted backup should fail SHA verification"


# ===== Server restart data integrity =====

def test_restart_preserves_all_data():
    """Simulate full server restart and verify all player data is intact."""
    db, config = _make_db()
    auth = AuthManager(db)

    # FIX: passwords must be 6+ chars (register enforces len(password) >= 6)
    auth.register('player1', 'pass123', 'Player1')
    auth.register('player2', 'pass456', 'Player2')

    ok1, _, data1 = auth.login('player1', 'pass123')
    ok2, _, data2 = auth.login('player2', 'pass456')
    assert ok1 and ok2

    db.execute("UPDATE player_resources SET wood=555555 WHERE player_id=?", (data1['player_id'],))
    db.execute("UPDATE players SET level=5 WHERE id=?", (data1['player_id'],))

    db2 = Database(config)
    auth2 = AuthManager(db2)

    p1 = db2.query_one("SELECT * FROM players WHERE id=?", (data1['player_id'],))
    assert p1['level'] == 5

    r1 = db2.query_one("SELECT * FROM player_resources WHERE player_id=?", (data1['player_id'],))
    assert r1['wood'] == 555555

    p2 = db2.query_one("SELECT * FROM players WHERE id=?", (data2['player_id'],))
    assert p2['name'] == 'Player2'

    r2 = db2.query_one("SELECT * FROM player_resources WHERE player_id=?", (data2['player_id'],))
    assert r2['wood'] == 100000

    assert auth2.login_by_token(data1['token']) is not None
    assert auth2.login_by_token(data2['token']) is not None

    b1 = db2.query_all("SELECT * FROM city_buildings WHERE player_id=?", (data1['player_id'],))
    assert len(b1) == 7
    b2 = db2.query_all("SELECT * FROM city_buildings WHERE player_id=?", (data2['player_id'],))
    assert len(b2) == 7


# ===== Shop integration =====

def test_shop_buy_and_idempotency():
    db, _ = _make_db()
    auth = AuthManager(db)
    ok, msg, pid = auth.register('shopuser', 'shoppass')
    assert ok

    from server.handlers.shop_handler import ShopHandler
    import logging
    logger = logging.getLogger('test')
    logger.setLevel(logging.WARNING)
    enc = SFSEncoder()
    handler = ShopHandler(db, enc, logger, None)
    session = _make_session(pid)

    params = SFSObject()
    params.put_utf_string('c', 'shop.buy')
    params.put_utf_string('itemId', 'res_small')
    params.put_utf_string('cmdId', 'buy-001')

    asyncio.get_event_loop().run_until_complete(handler.handle_buy(session, params))

    purchases = db.query_all("SELECT * FROM shop_purchases WHERE player_id=?", (pid,))
    assert len(purchases) == 1

    res = db.query_one("SELECT * FROM player_resources WHERE player_id=?", (pid,))
    assert res['wood'] == 100000 + 50000
    assert res['food'] == 100000 + 50000
    assert res['iron'] == 100000 + 50000
    assert res['gold'] == 10000 - 1000

    session2 = _make_session(pid)
    asyncio.get_event_loop().run_until_complete(handler.handle_buy(session2, params))
    purchases = db.query_all("SELECT * FROM shop_purchases WHERE player_id=?", (pid,))
    assert len(purchases) == 1, "Duplicate cmdId should not create second purchase"
