import json
from sfs.types import SFSObject, SFSArray
from .base_handler import BaseHandler


class ShopHandler(BaseHandler):
    async def handle_list(self, session, params):
        items = self.db.query_all("SELECT * FROM shop_items WHERE active=1")
        resp = SFSObject()
        resp.put_utf_string('c', 'shop.list')
        arr = SFSArray()
        for item in items:
            io = SFSObject()
            io.put_utf_string('id', item['item_id'])
            io.put_utf_string('name', item['name'])
            io.put_utf_string('currency', item['cost_currency'])
            io.put_int('cost', item['cost_amount'])
            io.put_int('limitPerDay', item['limit_per_day'])
            arr.add_sfs_object(io)
        resp.put_sfs_array('items', arr)
        return self.enc.encode_message(1, 0, resp)

    async def handle_buy(self, session, params):
        pid = session.player_id
        cmd_id = self._get_cmd_id(params)
        if cmd_id and self._already_done(pid, cmd_id):
            return self._error('shop.buy.error', 'duplicate request')
        iid = params.get_utf_string('itemId')
        item = self.db.query_one("SELECT * FROM shop_items WHERE item_id=? AND active=1", (iid,))
        if not item:
            return self._error('shop.buy.error', 'item not found')
        cur = item['cost_currency']
        cost = item['cost_amount']
        if item['limit_per_day'] > 0:
            today_count = self.db.query_one(
                "SELECT COUNT(*) as c FROM shop_purchases WHERE player_id=? AND item_id=? AND date(purchase_time) = date('now')",
                (pid, iid))['c']
            if today_count >= item['limit_per_day']:
                return self._error('shop.buy.error', 'daily limit reached')
        try:
            with self.db.transaction() as conn:
                r = conn.execute(f"SELECT {cur} FROM player_resources WHERE player_id=?", (pid,)).fetchone()
                if r[cur] < cost:
                    raise ValueError("insufficient funds")
                conn.execute(f"UPDATE player_resources SET {cur}={cur}-? WHERE player_id=?", (cost, pid))
                rewards = json.loads(item['reward_data'])
                for res_name, amount in rewards.items():
                    conn.execute(f"UPDATE player_resources SET {res_name}={res_name}+? WHERE player_id=?", (amount, pid))
                conn.execute(
                    "INSERT INTO shop_purchases (player_id,item_id,cost_currency,cost_amount,command_id) VALUES (?,?,?,?,?)",
                    (pid, iid, cur, cost, cmd_id))
                conn.execute("INSERT INTO audit_log (player_id,action,details,command_id) VALUES (?,'shop_buy',?,?)", (pid, iid, cmd_id))
        except ValueError as e:
            return self._error('shop.buy.error', str(e))
        if cmd_id:
            self._mark_done(pid, cmd_id)
        resp = SFSObject()
        resp.put_utf_string('c', 'shop.buy.success')
        resp.put_utf_string('itemId', iid)
        await session.send(self.enc.encode_message(1, 0, resp))
        await self._push_resources(session)
        return None
