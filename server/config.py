import os

class ServerConfig:
    host = os.getenv('LW_HOST', '0.0.0.0')
    public_ip = os.getenv('LW_PUBLIC_IP', '127.0.0.1')
    tcp_port = int(os.getenv('LW_TCP_PORT', '40133'))
    ws_port = int(os.getenv('LW_WS_PORT', '50133'))
    web_port = int(os.getenv('LW_WEB_PORT', '5000'))
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db_path = os.getenv('LW_DB_PATH', os.path.join(_base, 'data', 'lastwar.db'))
    backup_dir = os.getenv('LW_BACKUP_DIR', os.path.join(_base, 'backups'))
    log_dir = os.getenv('LW_LOG_DIR', os.path.join(_base, 'logs'))
    session_timeout = int(os.getenv('LW_SESSION_TIMEOUT', '3600'))
    tick_rate = float(os.getenv('LW_TICK_RATE', '1.0'))
    prod_multiplier = float(os.getenv('LW_PROD_MULTIPLIER', '1.0'))
    log_level = os.getenv('LW_LOG_LEVEL', 'INFO')
