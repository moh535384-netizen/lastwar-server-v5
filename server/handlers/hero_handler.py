from sfs.types import SFSObject, SFSArray
from .base_handler import BaseHandler


class HeroHandler(BaseHandler):
    async def handle_hero_data(self, session, params):
        pid = session.player_id
        heroes = self.db.query_all("SELECT * FROM heroes WHERE player_id=?", (pid,))
        resp = SFSObject()
        resp.put_utf_string('c', 'hero.data')
        arr = SFSArray()
        for h in heroes:
            ho = SFSObject()
            ho.put_int('id', h['id'])
            ho.put_int('templateId', h['template_id'])
            ho.put_int('level', h['level'])
            ho.put_int('exp', h['exp'])
            ho.put_int('star', h['star'])
            ho.put_utf_string('state', h['state'])
            arr.add_sfs_object(ho)
        resp.put_sfs_array('list', arr)
        return self.enc.encode_message(1, 0, resp)

    async def handle_hero_levelup(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('hero.levelup.error', 'duplicate request')
        hid = params.get_int('id')
        h = self.db.query_one("SELECT * FROM heroes WHERE id=? AND player_id=?", (hid, pid))
        if not h:
            return self._error('hero.levelup.error', 'hero not found')
        try:
            with self.db.transaction() as conn:
                r = conn.execute("SELECT gold FROM player_resources WHERE player_id=?", (pid,)).fetchone()
                cost = h['level'] * 1000
                if r['gold'] < cost:
                    raise ValueError("insufficient gold")
                conn.execute("UPDATE player_resources SET gold=gold-? WHERE player_id=?", (cost, pid))
                conn.execute("UPDATE heroes SET level=level+1, exp=0 WHERE id=?", (hid,))
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'hero_levelup',?,?)", (pid, str(hid), cmd_id))
            if cmd_id:
                self._mark_done(pid, cmd_id)
            resp = SFSObject()
            resp.put_utf_string('c', 'hero.levelup.success')
            resp.put_int('id', hid)
            resp.put_int('newLevel', h['level'] + 1)
            await session.send(self.enc.encode_message(1, 0, resp))
            await self._push_resources(session)
            return None
        except ValueError as e:
            return self._error('hero.levelup.error', str(e))
