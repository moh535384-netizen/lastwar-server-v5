import time
from sfs.types import SFSObject, SFSArray
from .base_handler import BaseHandler


# UNVERIFIED: Real values must be extracted from game table files
BUILDING_CONFIG = {
    'hq': {
        'max': 30,
        'time': {i: 30 * i * i for i in range(1, 31)},
        'wood': {i: 1000 * (2 ** (i - 1)) for i in range(1, 31)},
        'food': {i: 800 * (2 ** (i - 1)) for i in range(1, 31)},
        'iron': {i: 500 * (2 ** (i - 1)) for i in range(1, 31)},
    },
    'barracks': {
        'max': 30,
        'time': {i: 60 * i * i for i in range(1, 31)},
        'wood': {i: 500 * (2 ** (i - 1)) for i in range(1, 31)},
        'food': {i: 400 * (2 ** (i - 1)) for i in range(1, 31)},
        'iron': {i: 300 * (2 ** (i - 1)) for i in range(1, 31)},
    },
    'farm': {
        'max': 30, 'prod': 'food',
        'rate': {i: 100 * i for i in range(1, 31)},
        'time': {i: 30 * i * i for i in range(1, 31)},
        'wood': {i: 300 * (2 ** (i - 1)) for i in range(1, 31)},
        'food': {i: 0 for i in range(1, 31)},
        'iron': {i: 100 * (2 ** (i - 1)) for i in range(1, 31)},
    },
    'sawmill': {
        'max': 30, 'prod': 'wood',
        'rate': {i: 120 * i for i in range(1, 31)},
        'time': {i: 30 * i * i for i in range(1, 31)},
        'wood': {i: 0 for i in range(1, 31)},
        'food': {i: 200 * (2 ** (i - 1)) for i in range(1, 31)},
        'iron': {i: 100 * (2 ** (i - 1)) for i in range(1, 31)},
    },
    'ironmine': {
        'max': 30, 'prod': 'iron',
        'rate': {i: 80 * i for i in range(1, 31)},
        'time': {i: 30 * i * i for i in range(1, 31)},
        'wood': {i: 200 * (2 ** (i - 1)) for i in range(1, 31)},
        'food': {i: 200 * (2 ** (i - 1)) for i in range(1, 31)},
        'iron': {i: 0 for i in range(1, 31)},
    },
    'wall': {
        'max': 30,
        'time': {i: 120 * i * i for i in range(1, 31)},
        'wood': {i: 800 * (2 ** (i - 1)) for i in range(1, 31)},
        'food': {i: 600 * (2 ** (i - 1)) for i in range(1, 31)},
        'iron': {i: 400 * (2 ** (i - 1)) for i in range(1, 31)},
    },
}


class CityHandler(BaseHandler):
    async def handle_init(self, session, params):
        pid = session.player_id
        player = self.db.query_one("SELECT * FROM players WHERE id=?", (pid,))
        if not player:
            return None
        res = self.db.query_one("SELECT * FROM player_resources WHERE player_id=?", (pid,))
        buildings = self.db.query_all(
            "SELECT * FROM city_buildings WHERE player_id=? AND state!='demolished'", (pid,))
        heroes = self.db.query_all("SELECT * FROM heroes WHERE player_id=?", (pid,))
        marches = self.db.query_all(
            "SELECT * FROM marches WHERE player_id=? AND state NOT IN ('returned','cancelled')", (pid,))
        resp = SFSObject()
        resp.put_utf_string('c', 'init')
        resp.put_int('a', params.get_int('a', 0) if params else 0)
        po = SFSObject()
        po.put_int('id', player['id'])
        po.put_utf_string('name', player['name'])
        po.put_int('level', player['level'])
        po.put_int('exp', player['exp'])
        resp.put_sfs_object('player', po)
        ro = SFSObject()
        if res:
            ro.put_long('wood', res['wood'])
            ro.put_long('food', res['food'])
            ro.put_long('iron', res['iron'])
            ro.put_long('gold', res['gold'])
            ro.put_long('gems', res['gems'])
        resp.put_sfs_object('resources', ro)
        ba = SFSArray()
        for b in buildings:
            bo = SFSObject()
            bo.put_int('id', b['id'])
            bo.put_utf_string('type', b['building_type'])
            bo.put_int('level', b['level'])
            bo.put_int('x', b['position_x'])
            bo.put_int('y', b['position_y'])
            bo.put_int('z', b['position_z'])
            bo.put_utf_string('state', b['state'])
            if b['finish_time']:
                bo.put_long('finishTime', int(b['finish_time']))
            else:
                bo.put_null('finishTime')
            ba.add_sfs_object(bo)
        resp.put_sfs_array('buildings', ba)
        ha = SFSArray()
        for h in heroes:
            ho = SFSObject()
            ho.put_int('id', h['id'])
            ho.put_int('templateId', h['template_id'])
            ho.put_int('level', h['level'])
            ho.put_int('exp', h['exp'])
            ho.put_int('star', h['star'])
            ho.put_utf_string('state', h['state'])
            ha.add_sfs_object(ho)
        resp.put_sfs_array('heroes', ha)
        ma = SFSArray()
        for m in marches:
            mo = SFSObject()
            mo.put_int('id', m['id'])
            mo.put_utf_string('type', m['march_type'])
            mo.put_int('tx', m['target_x'])
            mo.put_int('ty', m['target_y'])
            mo.put_utf_string('state', m['state'])
            if m['arrive_time']:
                mo.put_long('arriveTime', int(m['arrive_time']))
            ma.add_sfs_object(mo)
        resp.put_sfs_array('marches', ma)
        return self.enc.encode_message(1, 0, resp)

    async def handle_build(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('build.error', 'duplicate request')
        btype = params.get_utf_string('type')
        x = params.get_int('x')
        y = params.get_int('y')
        z = params.get_int('z')
        if btype not in BUILDING_CONFIG:
            return self._error('build.error', 'invalid building type')
        cfg = BUILDING_CONFIG[btype]
        level = 1
        cw = cfg['wood'].get(level, 0)
        cf = cfg['food'].get(level, 0)
        ci = cfg['iron'].get(level, 0)
        try:
            with self.db.transaction() as conn:
                occ = conn.execute(
                    "SELECT 1 FROM city_buildings WHERE player_id=? AND position_x=? AND position_y=? AND position_z=? AND state!='demolished'",
                    (pid, x, y, z)).fetchone()
                if occ:
                    raise ValueError("position occupied")
                r = conn.execute("SELECT wood,food,iron FROM player_resources WHERE player_id=?", (pid,)).fetchone()
                if not r:
                    raise ValueError("resources not found")
                if r['wood'] < cw or r['food'] < cf or r['iron'] < ci:
                    raise ValueError("insufficient resources")
                conn.execute("UPDATE player_resources SET wood=wood-?,food=food-?,iron=iron-? WHERE player_id=?", (cw, cf, ci, pid))
                cnt = conn.execute("SELECT COUNT(*) as c FROM city_buildings WHERE player_id=? AND state!='demolished'", (pid,)).fetchone()['c']
                if cnt >= 50:
                    raise ValueError("building limit reached")
                ft = int(time.time()) + cfg['time'].get(level, 60)
                cur = conn.execute(
                    "INSERT INTO city_buildings (player_id,building_type,level,position_x,position_y,position_z,state,start_time,finish_time) VALUES (?,?,1,?,?,?,'building',?,?)",
                    (pid, btype, x, y, z, int(time.time()), ft))
                bid = cur.lastrowid
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'build',?,?)", (pid, f"{btype}@{x},{y},{z}", cmd_id))
            if cmd_id:
                self._mark_done(pid, cmd_id)
            resp = SFSObject()
            resp.put_utf_string('c', 'build.success')
            resp.put_int('id', bid)
            resp.put_utf_string('type', btype)
            resp.put_int('x', x)
            resp.put_int('y', y)
            resp.put_int('z', z)
            resp.put_int('level', level)
            resp.put_utf_string('state', 'building')
            resp.put_long('finishTime', ft)
            await session.send(self.enc.encode_message(1, 0, resp))
            await self._push_resources(session)
            return None
        except ValueError as e:
            return self._error('build.error', str(e))

    async def handle_upgrade(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('upgrade.error', 'duplicate request')
        bid = params.get_int('id')
        try:
            with self.db.transaction() as conn:
                b = conn.execute("SELECT * FROM city_buildings WHERE id=? AND player_id=?", (bid, pid)).fetchone()
                if not b:
                    raise ValueError("building not found")
                if b['state'] != 'completed':
                    raise ValueError("building is busy")
                bt = b['building_type']
                nl = b['level'] + 1
                cfg = BUILDING_CONFIG.get(bt, {})
                if nl > cfg.get('max', 30):
                    raise ValueError("max level reached")
                cw = cfg.get('wood', {}).get(nl, 0)
                cf = cfg.get('food', {}).get(nl, 0)
                ci = cfg.get('iron', {}).get(nl, 0)
                r = conn.execute("SELECT wood,food,iron FROM player_resources WHERE player_id=?", (pid,)).fetchone()
                if r['wood'] < cw or r['food'] < cf or r['iron'] < ci:
                    raise ValueError("insufficient resources")
                conn.execute("UPDATE player_resources SET wood=wood-?,food=food-?,iron=iron-? WHERE player_id=?", (cw, cf, ci, pid))
                ft = int(time.time()) + cfg.get('time', {}).get(nl, 60)
                conn.execute("UPDATE city_buildings SET state='upgrading',start_time=?,finish_time=? WHERE id=?", (int(time.time()), ft, bid))
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'upgrade',?,?)", (pid, f"{bt}->{nl}", cmd_id))
            if cmd_id:
                self._mark_done(pid, cmd_id)
            resp = SFSObject()
            resp.put_utf_string('c', 'upgrade.success')
            resp.put_int('id', bid)
            resp.put_int('newLevel', nl)
            resp.put_utf_string('state', 'upgrading')
            resp.put_long('finishTime', ft)
            await session.send(self.enc.encode_message(1, 0, resp))
            await self._push_resources(session)
            return None
        except ValueError as e:
            return self._error('upgrade.error', str(e))

    async def handle_speedup(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('speedup.error', 'duplicate request')
        bid = params.get_int('id')
        try:
            with self.db.transaction() as conn:
                b = conn.execute("SELECT * FROM city_buildings WHERE id=? AND player_id=?", (bid, pid)).fetchone()
                if not b or b['state'] not in ('building', 'upgrading'):
                    raise ValueError("not in progress")
                r = conn.execute("SELECT gems FROM player_resources WHERE player_id=?", (pid,)).fetchone()
                if r['gems'] < 50:
                    raise ValueError("not enough gems")
                conn.execute("UPDATE player_resources SET gems=gems-50 WHERE player_id=?", (pid,))
                new_lvl = 1 if b['state'] == 'building' else b['level'] + 1
                conn.execute("UPDATE city_buildings SET state='completed', level=? WHERE id=?", (new_lvl, bid))
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'speedup',?,?)", (pid, str(bid), cmd_id))
            if cmd_id:
                self._mark_done(pid, cmd_id)
            resp = SFSObject()
            resp.put_utf_string('c', 'speedup.success')
            resp.put_int('id', bid)
            resp.put_int('level', new_lvl)
            await session.send(self.enc.encode_message(1, 0, resp))
            await self._push_resources(session)
            return None
        except ValueError as e:
            return self._error('speedup.error', str(e))
