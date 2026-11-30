<?php
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    echo json_encode(['code' => 405, 'msg' => 'Method Not Allowed']);
    exit;
}

$input = json_decode(file_get_contents('php://input'), true) ?: $_POST;
$username = trim($input['username'] ?? '');
$password = trim($input['password'] ?? '');

if (empty($username) || empty($password)) {
    echo json_encode(['code' => 400, 'msg' => 'Username and password required']);
    exit;
}

$db_path = __DIR__ . '/../data/lastwar.db';
if (!file_exists($db_path)) {
    echo json_encode(['code' => 500, 'msg' => 'Database not initialized']);
    exit;
}

try {
    $db = new PDO('sqlite:' . $db_path);
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    $stmt = $db->prepare("SELECT * FROM accounts WHERE username = ?");
    $stmt->execute([$username]);
    $acc = $stmt->fetch(PDO::FETCH_ASSOC);

    if (!$acc) {
        echo json_encode(['code' => 401, 'msg' => 'Invalid credentials']);
        exit;
    }
    if ($acc['banned']) {
        echo json_encode(['code' => 403, 'msg' => 'Account banned']);
        exit;
    }

    $salt = hex2bin($acc['salt']);
    $computed = hash_pbkdf2('sha256', $password, $salt, 200000);

    if (!hash_equals($acc['password_hash'], $computed)) {
        echo json_encode(['code' => 401, 'msg' => 'Invalid credentials']);
        exit;
    }

    $stmt = $db->prepare(
        "UPDATE accounts SET last_login = datetime('now'), login_count = login_count + 1 WHERE id = ?");
    $stmt->execute([$acc['id']]);

    $stmt = $db->prepare("SELECT id, name, level FROM players WHERE account_id = ?");
    $stmt->execute([$acc['id']]);
    $player = $stmt->fetch(PDO::FETCH_ASSOC);

    if (!$player) {
        echo json_encode(['code' => 404, 'msg' => 'No player profile']);
        exit;
    }

    $stmt = $db->prepare("UPDATE players SET last_login = datetime('now') WHERE id = ?");
    $stmt->execute([$player['id']]);

    $token = bin2hex(random_bytes(32));
    $expires = time() + 3600;

    $stmt = $db->prepare(
        "INSERT INTO persistent_sessions (token, account_id, player_id, created_at, expires_at, ip_address)
         VALUES (?, ?, ?, ?, ?, ?)");
    $stmt->execute([
        $token, $acc['id'], $player['id'], time(), $expires,
        $_SERVER['REMOTE_ADDR'] ?? ''
    ]);

    $server_ip = getenv('LW_PUBLIC_IP') ?: '127.0.0.1';

    echo json_encode([
        'code' => 200,
        'msg' => 'success',
        'data' => [
            'token' => $token,
            'expires' => $expires,
            'account_id' => (int)$acc['id'],
            'player_id' => (int)$player['id'],
            'player_name' => $player['name'],
            'level' => (int)$player['level'],
            'server' => [
                'host' => $server_ip,
                'port' => 40133,
                'ws_port' => 50133
            ]
        ]
    ]);

} catch (Exception $e) {
    error_log('login.php: ' . $e->getMessage());
    echo json_encode(['code' => 500, 'msg' => 'Server error']);
}
