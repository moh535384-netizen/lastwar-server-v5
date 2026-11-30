from sfs.types import SFSObject


class BaseHandler:
    def __init__(self, db, encoder, logger, sessions):
        self.db = db
        self.enc = encoder
        self.log = logger
        self.sessions = sessions

    def _get_cmd_id(self, params):
        if not params:
            return ''
        v = params.get('cmdId', '')
        return str(v) if v else ''

    def _already_done(self, player_id, cmd_id):
        return self.db.is_command_processed(player_id, cmd_id)

    def _mark_done(self, player_id, cmd_id, result=''):
        self.db.mark_command_processed(player_id, cmd_id, result)

    async def _push_resources(self, session):
        if not session.player_id:
            return
        res = self.db.query_one(
            "SELECT * FROM player_resources WHERE player_id=?", (session.player_id,))
        if not res:
            return
        n = SFSObject()
        n.put_utf_string('c', 'push.resource.info')
        n.put_long('wood', res['wood'])
        n.put_long('food', res['food'])
        n.put_long('iron', res['iron'])
        n.put_long('gold', res['gold'])
        n.put_long('gems', res['gems'])
        await session.send(self.enc.encode_message(1, 0, n))

    def _error(self, cmd, reason):
        e = SFSObject()
        e.put_utf_string('c', cmd)
        e.put_utf_string('reason', reason)
        return self.enc.encode_message(1, 0, e)
