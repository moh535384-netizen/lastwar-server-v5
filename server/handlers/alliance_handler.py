from sfs.types import SFSObject
from .base_handler import BaseHandler


class AllianceHandler(BaseHandler):
    async def handle_create(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        name = params.get_utf_string('name')
        tag = params.get_utf_string('tag', name[:5] if name else '')
        if not name or len(name) < 2:
            return self._error('alliance.create.error', 'name too short')
        if self.db.query_one("SELECT id FROM alliances WHERE name=?", (name,)):
            return self._error('alliance.create.error', 'name already exists')
        if self.db.query_one("SELECT alliance_id FROM alliance_members WHERE player_id=?", (pid,)):
            return self._error('alliance.create.error', 'already in an alliance')
        try:
            with self.db.transaction() as conn:
                cur = conn.execute("INSERT INTO alliances (name,tag,leader_id,member_count) VALUES (?,?,?,1)", (name, tag, pid))
                aid = cur.lastrowid
                conn.execute("INSERT INTO alliance_members (alliance_id,player_id,role) VALUES (?,?,'leader')", (aid, pid))
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'alliance_create',?,?)", (pid, name, cmd_id))
        except Exception as e:
            return self._error('alliance.create.error', str(e))
        if cmd_id:
            self._mark_done(pid, cmd_id)
        resp = SFSObject()
        resp.put_utf_string('c', 'alliance.create.success')
        resp.put_int('id', aid)
        resp.put_utf_string('name', name)
        resp.put_utf_string('tag', tag)
        return self.enc.encode_message(1, 0, resp)

    async def handle_join(self, session, params):
        pid = session.player_id
        aid = params.get_int('id')
        a = self.db.query_one("SELECT * FROM alliances WHERE id=?", (aid,))
        if not a:
            return self._error('alliance.join.error', 'alliance not found')
        if a['member_count'] >= a['max_members']:
            return self._error('alliance.join.error', 'alliance is full')
        try:
            with self.db.transaction() as conn:
                conn.execute("INSERT INTO alliance_members (alliance_id,player_id,role) VALUES (?,?,'member')", (aid, pid))
                conn.execute("UPDATE alliances SET member_count=member_count+1 WHERE id=?", (aid,))
                conn.execute("INSERT INTO audit_log (player_id,action,details) VALUES (?,'alliance_join',?)", (pid, str(aid)))
        except Exception:
            return self._error('alliance.join.error', 'already a member')
        resp = SFSObject()
        resp.put_utf_string('c', 'alliance.join.success')
        resp.put_int('id', aid)
        return self.enc.encode_message(1, 0, resp)

    async def handle_info(self, session, params):
        aid = params.get_int('id', 0)
        if not aid:
            m = self.db.query_one("SELECT alliance_id FROM alliance_members WHERE player_id=?", (session.player_id,))
            if m:
                aid = m['alliance_id']
        a = self.db.query_one("SELECT * FROM alliances WHERE id=?", (aid,))
        resp = SFSObject()
        resp.put_utf_string('c', 'alliance.info')
        if a:
            resp.put_int('id', a['id'])
            resp.put_utf_string('name', a['name'])
            resp.put_utf_string('tag', a['tag'] or '')
            resp.put_int('memberCount', a['member_count'])
            resp.put_int('maxMembers', a['max_members'])
            resp.put_int('level', a['level'])
        return self.enc.encode_message(1, 0, resp)

    async def handle_quit(self, session, params):
        pid = session.player_id
        m = self.db.query_one("SELECT * FROM alliance_members WHERE player_id=?", (pid,))
        if not m:
            return self._error('alliance.quit.error', 'not in an alliance')
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM alliance_members WHERE player_id=?", (pid,))
            conn.execute("UPDATE alliances SET member_count=member_count-1 WHERE id=?", (m['alliance_id'],))
            conn.execute("INSERT INTO audit_log (player_id,action,details) VALUES (?,'alliance_quit',?)", (pid, str(m['alliance_id'])))
        resp = SFSObject()
        resp.put_utf_string('c', 'alliance.quit.success')
        return self.enc.encode_message(1, 0, resp)
