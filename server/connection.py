from sfs.encoder import SFSEncoder
from sfs.types import SFSObject, SFSArray
from server.handlers.city_handler import CityHandler
from server.handlers.resource_handler import ResourceHandler
from server.handlers.march_handler import MarchHandler
from server.handlers.hero_handler import HeroHandler
from server.handlers.alliance_handler import AllianceHandler
from server.handlers.shop_handler import ShopHandler

CONTROLLER_SYSTEM = 0
CONTROLLER_EXTENSION = 1


class ConnectionHandler:
    def __init__(self, db, auth, sessions, logger):
        self.db = db
        self.auth = auth
        self.sessions = sessions
        self.logger = logger
        self.encoder = SFSEncoder()
        self.city = CityHandler(db, self.encoder, logger, sessions)
        self.resource = ResourceHandler(db, self.encoder, logger, sessions)
        self.march = MarchHandler(db, self.encoder, logger, sessions)
        self.hero = HeroHandler(db, self.encoder, logger, sessions)
        self.alliance = AllianceHandler(db, self.encoder, logger, sessions)
        self.shop = ShopHandler(db, self.encoder, logger, sessions)

    async def process_data(self, session, data):
        if not session.check_rate():
            self.logger.warning(f"Rate limit: #{session.session_id}")
            return []
        try:
            messages = session.decoder.feed(data)
            for msg in messages:
                await self._route(session, msg)
            return []
        except Exception as e:
            self.logger.error(f"Decode error #{session.session_id}: {e}")
            return []

    async def _route(self, session, msg):
        cid = msg.get('controller_id')
        aid = msg.get('action_id')
        params = msg.get('params')
        if cid == CONTROLLER_SYSTEM:
            return await self._system(session, aid, params)
        elif cid == CONTROLLER_EXTENSION:
            return await self._extension(session, params)
        return None

    async def _system(self, session, aid, params):
        if aid == 1:
            return await self._login(session, params)
        elif aid == 2:
            if session.auth_token:
                self.auth.logout(session.auth_token)
            session.authenticated = False
            return None
        return None

    async def _login(self, session, params):
        if not params:
            return None
        username = params.get_utf_string('un', '')
        password = params.get_utf_string('pw', '')
        token = params.get_utf_string('tk', '')
        data = None
        if token:
            data = self.auth.login_by_token(token)
        if data is None and username and password:
            ok, msg, data = self.auth.login(username, password)
            if not ok:
                data = None
        if data is None:
            err = SFSObject()
            err.put_utf_string('c', 'login.error')
            err.put_utf_string('reason', 'invalid credentials')
            await session.send(self.encoder.encode_message(0, 1, err))
            return None
        session.account_id = data['account_id']
        session.player_id = data['player_id']
        session.auth_token = data['token']
        session.authenticated = True
        self.logger.info(f"Login OK: #{session.session_id} player={data['player_id']}")
        resp = SFSObject()
        resp.put_utf_string('c', 'login.success')
        resp.put_int('playerId', data['player_id'])
        resp.put_utf_string('token', data['token'])
        rooms = SFSArray()
        r = SFSObject()
        r.put_int('id', 1)
        r.put_utf_string('name', 'World')
        rooms.add_sfs_object(r)
        resp.put_sfs_array('rooms', rooms)
        await session.send(self.encoder.encode_message(0, 1, resp))
        return None

    async def _extension(self, session, params):
        if params is None:
            return None
        cmd = params.get_utf_string('c', '')
        if not session.authenticated and cmd not in ('login', 'heartbeat'):
            self.logger.warning(f"Unauth '{cmd}' from #{session.session_id}")
            return None
        handlers = {
            'init': self.city.handle_init,
            'build': self.city.handle_build,
            'upgrade': self.city.handle_upgrade,
            'speedup': self.city.handle_speedup,
            'resource.info': self.resource.handle_resource_info,
            'march': self.march.handle_march,
            'gather': self.march.handle_gather,
            'recall': self.march.handle_recall,
            'hero.data': self.hero.handle_hero_data,
            'hero.levelup': self.hero.handle_hero_levelup,
            'alliance.create': self.alliance.handle_create,
            'alliance.join': self.alliance.handle_join,
            'alliance.info': self.alliance.handle_info,
            'alliance.quit': self.alliance.handle_quit,
            'shop.list': self.shop.handle_list,
            'shop.buy': self.shop.handle_buy,
        }
        h = handlers.get(cmd)
        if h:
            try:
                result = await h(session, params)
                if result:
                    await session.send(result)
                return None
            except Exception as e:
                self.logger.error(f"Handler '{cmd}': {e}")
                err = SFSObject()
                err.put_utf_string('c', f'{cmd}.error')
                err.put_utf_string('reason', 'internal error')
                await session.send(self.encoder.encode_message(1, 0, err))
                return None
        self.logger.warning(f"No handler: {cmd}")
        return None

    def on_disconnect(self, session):
        if session.auth_token:
            self.auth.logout(session.auth_token)
