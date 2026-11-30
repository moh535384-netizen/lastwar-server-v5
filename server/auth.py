import hashlib
import secrets
import time


class AuthManager:
    def __init__(self, db, timeout=3600):
        self.db = db
        self.timeout = timeout
        self._mem = {}

    def register(self, username, password, device_id=''):
        if not username or len(username) < 3:
            return False, "Username must be 3+ characters", None
        if not password or len(password) < 6:
            return False, "Password must be 6+ characters", None
        if self.db.query_one("SELECT id FROM accounts WHERE username=?", (username,)):
            return False, "Username already exists", None
        salt = secrets.token_bytes(32)
        ph = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 200000).hex()
        aid = self.db.execute(
            "INSERT INTO accounts (username,password_hash,salt,device_id,created_at) VALUES (?,?,?,?,datetime('now'))",
            (username, ph, salt.hex(), device_id))
        return True, "OK", aid

    def login(self, username, password):
        acc = self.db.query_one("SELECT * FROM accounts WHERE username=?", (username,))
        if not acc:
            return False, "Invalid credentials", None
        if acc['banned']:
            return False, "Account banned", None
        salt = bytes.fromhex(acc['salt'])
        computed = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 200000).hex()
        if not secrets.compare_digest(acc['password_hash'], computed):
            return False, "Invalid credentials", None
        self.db.execute(
            "UPDATE accounts SET last_login=datetime('now'), login_count=login_count+1 WHERE id=?", (acc['id'],))
        player = self.db.query_one("SELECT * FROM players WHERE account_id=?", (acc['id'],))
        if not player:
            return False, "No player profile", None
        token = secrets.token_hex(32)
        expires = int(time.time()) + self.timeout
        self.db.execute(
            "INSERT INTO persistent_sessions (token,account_id,player_id,created_at,expires_at) VALUES (?,?,?,?,?)",
            (token, acc['id'], player['id'], int(time.time()), expires))
        data = {'account_id': acc['id'], 'player_id': player['id'], 'token': token}
        self._mem[token] = {**data, 'last_activity': time.time()}
        return True, "OK", data

    def login_by_token(self, token):
        if not token:
            return None
        m = self._mem.get(token)
        if m and time.time() - m['last_activity'] < self.timeout:
            m['last_activity'] = time.time()
            return m
        s = self.db.query_one(
            "SELECT * FROM persistent_sessions WHERE token=? AND expires_at > ?",
            (token, int(time.time())))
        if not s:
            return None
        data = {'account_id': s['account_id'], 'player_id': s['player_id'],
                'token': token, 'last_activity': time.time()}
        self._mem[token] = data
        return data

    def logout(self, token):
        if not token:
            return False
        self._mem.pop(token, None)
        self.db.execute("DELETE FROM persistent_sessions WHERE token=?", (token,))
        return True

    def validate(self, token):
        return self.login_by_token(token)

    def create_player(self, account_id, player_name):
        existing = self.db.query_one("SELECT id FROM players WHERE account_id=?", (account_id,))
        if existing:
            return existing['id']
        import time as t
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO players (account_id,name,level,exp,created_at,last_login) VALUES (?,?,1,0,datetime('now'),datetime('now'))",
                (account_id, player_name))
            pid = cur.lastrowid
            conn.execute(
                "INSERT INTO player_resources (player_id,wood,food,iron,gold,gems,last_update) VALUES (?,?,?,?,?,?,?)",
                (pid, 100000, 100000, 100000, 10000, 1000, int(t.time())))
            initial = [
                ('hq', 0, 0, 0),
                ('farm', 10, 0, 0),
                ('farm', 20, 0, 0),
                ('sawmill', 10, 5, 0),
                ('sawmill', 20, 5, 0),
                ('ironmine', 15, 10, 0),
                ('wall', 30, 0, 0),
            ]
            for btype, x, y, z in initial:
                conn.execute(
                    "INSERT INTO city_buildings (player_id,building_type,level,position_x,position_y,position_z,state,created_at) VALUES (?,?,1,?,?,?,'completed',datetime('now'))",
                    (pid, btype, x, y, z))
            for template_id in (1, 2, 3):
                conn.execute(
                    "INSERT OR IGNORE INTO heroes (player_id,template_id,level,exp,star,state,created_at) VALUES (?,?,1,0,1,'idle',datetime('now'))",
                    (pid, template_id))
        return pid
