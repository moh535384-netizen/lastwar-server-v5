import time
import threading
from sfs.decoder import SFSDecoder


class GameSession:
    def __init__(self, sid, transport, is_ws=False):
        self.session_id = sid
        self.transport = transport
        self.is_ws = is_ws
        self.account_id = None
        self.player_id = None
        self.auth_token = None
        self.authenticated = False
        self.decoder = SFSDecoder()
        self.msg_count = 0
        self.window_start = time.time()
        self.max_rate = 50

    def check_rate(self):
        now = time.time()
        if now - self.window_start >= 1.0:
            self.msg_count = 0
            self.window_start = now
        self.msg_count += 1
        return self.msg_count <= self.max_rate

    async def send(self, data):
        if not self.transport:
            return
        try:
            if self.is_ws:
                await self.transport.send(data)
            else:
                self.transport.write(data)
                await self.transport.drain()
        except Exception:
            pass


class SessionManager:
    def __init__(self):
        self._sessions = {}
        self._lock = threading.RLock()
        self._next = 1

    def create(self, transport, is_ws=False):
        with self._lock:
            s = GameSession(self._next, transport, is_ws)
            self._next += 1
            self._sessions[s.session_id] = s
            return s

    def remove(self, sid):
        with self._lock:
            return self._sessions.pop(sid, None)

    def get_by_player(self, pid):
        with self._lock:
            for s in self._sessions.values():
                if s.player_id == pid:
                    return s
        return None

    def count(self):
        with self._lock:
            return len(self._sessions)
