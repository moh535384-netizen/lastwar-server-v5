import asyncio
import signal
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.config import ServerConfig
from server.database import Database
from server.auth import AuthManager
from server.session import SessionManager
from server.connection import ConnectionHandler
from server.game_loop import GameLoop


def setup_logger(config):
    import logging
    os.makedirs(config.log_dir, exist_ok=True)
    fmt = logging.Formatter('[%(asctime)s] %(levelname)s %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    logger = logging.getLogger('lastwar')
    logger.setLevel(getattr(logging, config.log_level, logging.INFO))
    if not logger.handlers:
        fh = logging.FileHandler(os.path.join(config.log_dir, 'server.log'))
        fh.setFormatter(fmt)
        logger.addHandler(fh)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


class LastWarServer:
    def __init__(self):
        self.config = ServerConfig()
        self.logger = setup_logger(self.config)
        self.db = Database(self.config)
        self.auth = AuthManager(self.db, self.config.session_timeout)
        self.sessions = SessionManager()
        self.handler = ConnectionHandler(self.db, self.auth, self.sessions, self.logger)
        self.game_loop = GameLoop(self.db, self.sessions, self.logger, self.config)
        self._running = False

    async def start(self):
        self.logger.info("=" * 50)
        self.logger.info("  LAST WAR PRIVATE SERVER v5.0")
        self.logger.info("=" * 50)
        self.logger.info(f"  TCP: {self.config.host}:{self.config.tcp_port}")
        self.logger.info(f"  WS:  {self.config.host}:{self.config.ws_port}")
        self.logger.info(f"  DB:  {self.config.db_path}")
        self.logger.info("=" * 50)
        self._running = True
        tcp = await asyncio.start_server(self._tcp_conn, self.config.host, self.config.tcp_port)
        self.logger.info(f"[TCP] Listening on {self.config.host}:{self.config.tcp_port}")
        ws_server = None
        try:
            import websockets
            ws_server = await websockets.serve(self._ws_conn, self.config.host, self.config.ws_port)
            self.logger.info(f"[WS]  Listening on {self.config.host}:{self.config.ws_port}")
        except ImportError:
            self.logger.warning("[WS]  websockets not installed")
        loop_task = asyncio.create_task(self.game_loop.run())
        stop = asyncio.Event()
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:
                pass
        self.logger.info("[OK] Server started. Ctrl+C to stop.")
        await stop.wait()
        self.logger.info("[SHUTDOWN] Stopping...")
        self._running = False
        self.game_loop.stop()
        tcp.close()
        await tcp.wait_closed()
        if ws_server:
            ws_server.close()
            await ws_server.wait_closed()
        loop_task.cancel()
        self.logger.info("[OK] Server stopped.")

    async def _tcp_conn(self, reader, writer):
        session = self.sessions.create(writer, is_ws=False)
        addr = writer.get_extra_info('peername')
        self.logger.info(f"[TCP] #{session.session_id} from {addr}")
        try:
            while self._running:
                data = await reader.read(4096)
                if not data:
                    break
                await self.handler.process_data(session, data)
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        except Exception as e:
            self.logger.error(f"[TCP] #{session.session_id}: {e}")
        finally:
            self.handler.on_disconnect(session)
            self.sessions.remove(session.session_id)
            writer.close()
            self.logger.info(f"[TCP] #{session.session_id} disconnected")

    async def _ws_conn(self, websocket, path):
        session = self.sessions.create(websocket, is_ws=True)
        self.logger.info(f"[WS] #{session.session_id} connected")
        try:
            async for message in websocket:
                if isinstance(message, bytes):
                    await self.handler.process_data(session, message)
        except Exception as e:
            self.logger.error(f"[WS] #{session.session_id}: {e}")
        finally:
            self.handler.on_disconnect(session)
            self.sessions.remove(session.session_id)
            self.logger.info(f"[WS] #{session.session_id} disconnected")


def main():
    server = LastWarServer()
    try:
        asyncio.run(server.start())
    except KeyboardInterrupt:
        print("\n[OK] Shutdown complete.")


if __name__ == '__main__':
    main()
