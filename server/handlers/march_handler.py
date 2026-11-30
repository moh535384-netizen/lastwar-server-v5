import time
from sfs.types import SFSObject
from .base_handler import BaseHandler


class MarchHandler(BaseHandler):
    async def handle_march(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('march.error', 'duplicate request')
        tx = params.get_int('tx')
        ty = params.get_int('ty')
        mtype = params.get_utf_string('type', 'gather')
        troops = params.get_utf_string('troops', '{}')
        now = int(time.time())
        distance = max(abs(tx) + abs(ty), 1)
        travel = 10 + distance * 2
        arrive = now + travel
        mid = self.db.execute(
            "INSERT INTO marches (player_id,march_type,target_x,target_y,troops,state,start_time,arrive_time) VALUES (?,?,?,?,?,'marching',?,?)",
            (pid, mtype, tx, ty, troops, now, arrive))
        if cmd_id:
            self._mark_done(pid, cmd_id)
        self.db.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'march',?,?)", (pid, f"{mtype}->({tx},{ty})", cmd_id))
        resp = SFSObject()
        resp.put_utf_string('c', 'march.success')
        resp.put_int('id', mid)
        resp.put_int('tx', tx)
        resp.put_int('ty', ty)
        resp.put_utf_string('state', 'marching')
        resp.put_long('arriveTime', arrive)
        return self.enc.encode_message(1, 0, resp)

    async def handle_gather(self, session, params):
        return await self.handle_march(session, params)

    async def handle_recall(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('recall.error', 'duplicate request')
        mid = params.get_int('id')
        m = self.db.query_one("SELECT * FROM marches WHERE id=? AND player_id=?", (mid, pid))
        if not m or m['state'] in ('returned', 'cancelled'):
            return self._error('recall.error', 'march not found or already done')
        now = int(time.time())
        self.db.execute("UPDATE marches SET state='returning', return_time=? WHERE id=?", (now + 15, mid))
        if cmd_id:
            self._mark_done(pid, cmd_id)
        resp = SFSObject()
        resp.put_utf_string('c', 'recall.success')
        resp.put_int('id', mid)
        resp.put_utf_string('state', 'returning')
        return self.enc.encode_message(1, 0, resp)
