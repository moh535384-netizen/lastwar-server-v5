from sfs.types import SFSObject
from .base_handler import BaseHandler


class ResourceHandler(BaseHandler):
    async def handle_resource_info(self, session, params):
        pid = session.player_id
        res = self.db.query_one("SELECT * FROM player_resources WHERE player_id=?", (pid,))
        resp = SFSObject()
        resp.put_utf_string('c', 'resource.info')
        if res:
            resp.put_long('wood', res['wood'])
            resp.put_long('food', res['food'])
            resp.put_long('iron', res['iron'])
            resp.put_long('gold', res['gold'])
            resp.put_long('gems', res['gems'])
        return self.enc.encode_message(1, 0, resp)
