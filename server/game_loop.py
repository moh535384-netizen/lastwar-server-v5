import asyncio
import time
from sfs.types import SFSObject


class GameLoop:
    def __init__(self, db, sessions, logger, config):
        self.db = db
        self.sessions = sessions
        self.log = logger
        self.cfg = config
        self._tick = 0
        self._running = False

    async def run(self):
        self._running = True
        self.log.info(f"[GAME] Loop started (tick={self.cfg.tick_rate}s)")
        while self._running:
            try:
                start = time.time()
                self._tick += 1
                self._tick_once()
                elapsed = time.time() - start
                await asyncio.sleep(max(0, self.cfg.tick_rate - elapsed))
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.log.error(f"[GAME] Tick error: {e}")
                await asyncio.sleep(1)

    def _tick_once(self):
        now = int(time.time())
        if self._tick % 10 == 0:
            self._process_buildings(now)
            self._process_production(now)
        if self._tick % 5 == 0:
            self._process_marches(now)

    def _process_buildings(self, now):
        completed = self.db.query_all(
            "SELECT * FROM city_buildings WHERE state IN ('building','upgrading') AND finish_time<=?", (now,))
        for b in completed:
            try:
                nl = 1 if b['state'] == 'building' else b['level'] + 1
                with self.db.transaction() as conn:
                    conn.execute("UPDATE city_buildings SET level=?, state='completed' WHERE id=?", (nl, b['id']))
                s = self.sessions.get_by_player(b['player_id'])
                if s:
                    n = SFSObject()
                    n.put_utf_string('c', 'push.building.complete')
                    n.put_int('id', b['id'])
                    n.put_int('level', nl)
                    asyncio.get_event_loop().create_task(s.send(self._enc_msg(n)))
            except Exception as e:
                self.log.error(f"[GAME] building: {e}")

    def _process_production(self, now):
        players = self.db.query_all(
            "SELECT DISTINCT player_id FROM city_buildings WHERE building_type IN ('farm','sawmill','ironmine') AND state='completed'")
        for p in players:
            pid = p['player_id']
            rates = self.db.query_one(
                """SELECT
                    SUM(CASE WHEN building_type='farm' THEN level*100 ELSE 0 END) as food_rate,
                    SUM(CASE WHEN building_type='sawmill' THEN level*120 ELSE 0 END) as wood_rate,
                    SUM(CASE WHEN building_type='ironmine' THEN level*80 ELSE 0 END) as iron_rate
                FROM city_buildings
                WHERE player_id=? AND building_type IN ('farm','sawmill','ironmine') AND state='completed'""", (pid,))
            if not rates:
                continue
            res = self.db.query_one("SELECT last_update FROM player_resources WHERE player_id=?", (pid,))
            if not res:
                continue
            lu = res['last_update'] or now
            hrs = max(0, (now - lu) / 3600.0)
            if hrs > 0:
                wg = int((rates['wood_rate'] or 0) * hrs * self.cfg.prod_multiplier)
                fg = int((rates['food_rate'] or 0) * hrs * self.cfg.prod_multiplier)
                ig = int((rates['iron_rate'] or 0) * hrs * self.cfg.prod_multiplier)
                if wg > 0 or fg > 0 or ig > 0:
                    self.db.execute(
                        "UPDATE player_resources SET wood=wood+?,food=food+?,iron=iron+?,last_update=? WHERE player_id=?",
                        (wg, fg, ig, now, pid))

    def _process_marches(self, now):
        marches = self.db.query_all("SELECT * FROM marches WHERE state='marching' AND arrive_time<=?", (now,))
        for m in marches:
            try:
                if m['march_type'] == 'gather':
                    new_state = 'gathering'
                    with self.db.transaction() as conn:
                        conn.execute("UPDATE marches SET state='gathering', arrive_time=?, return_time=? WHERE id=?", (now, now + 3600, m['id']))
                else:
                    new_state = 'returned'
                    with self.db.transaction() as conn:
                        conn.execute("UPDATE marches SET state='returned', return_time=? WHERE id=?", (now, m['id']))
                s = self.sessions.get_by_player(m['player_id'])
                if s:
                    n = SFSObject()
                    n.put_utf_string('c', 'push.march.arrive')
                    n.put_int('id', m['id'])
                    n.put_utf_string('state', new_state)
                    asyncio.get_event_loop().create_task(s.send(self._enc_msg(n)))
            except Exception as e:
                self.log.error(f"[GAME] march: {e}")

    def _enc_msg(self, obj):
        from sfs.encoder import SFSEncoder
        return SFSEncoder().encode_message(1, 0, obj)

    def stop(self):
        self._running = False
