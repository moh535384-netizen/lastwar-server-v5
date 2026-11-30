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
$player_name = trim($input['player_name'] ?? $username);

if (strlen($username) < 3) {
    echo json_encode(['code' => 400, 'msg' => 'Username must be 3+ characters']);
    exit;
}
if (strlen($password) < 6) {
    echo json_encode(['code' => 400, 'msg' => 'Password must be 6+ characters']);
    exit;
}

$db_path = __DIR__ . '/../data/lastwar.db';
if (!file_exists($db_path)) {
    echo json_encode(['code' => 500, 'msg' => 'Database not initialized. Start the game server first.']);
    exit;
}

try {
    $db = new PDO('sqlite:' . $db_path);
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $db->exec("BEGIN IMMEDIATE");

    $stmt = $db->prepare("SELECT id FROM accounts WHERE username = ?");
    $stmt->execute([$username]);
    if ($stmt->fetch()) {
        $db->exec("ROLLBACK");
        echo json_encode(['code' => 409, 'msg' => 'Username already exists']);
        exit;
    }

    $stmt = $db->prepare("SELECT id FROM players WHERE name = ?");
    $stmt->execute([$player_name]);
    if ($stmt->fetch()) {
        $db->exec("ROLLBACK");
        echo json_encode(['code' => 409, 'msg' => 'Player name already exists']);
        exit;
    }

    $salt = random_bytes(32);
    $hash = hash_pbkdf2('sha256', $password, $salt, 200000);

    $stmt = $db->prepare(
        "INSERT INTO accounts (username, password_hash, salt, created_at, last_login)
         VALUES (?, ?, ?, datetime('now'), datetime('now'))");
    $stmt->execute([$username, $hash, bin2hex($salt)]);
    $account_id = $db->lastInsertId();

    $stmt = $db->prepare(
        "INSERT INTO players (account_id, name, level, exp, created_at, last_login)
         VALUES (?, ?, 1, 0, datetime('now'), datetime('now'))");
    $stmt->execute([$account_id, $player_name]);
    $player_id = $db->lastInsertId();

    $stmt = $db->prepare(
        "INSERT INTO player_resources (player_id, wood, food, iron, gold, gems, last_update)
         VALUES (?, 100000, 100000, 100000, 10000, 1000, ?)");
    $stmt->execute([$player_id, time()]);

    $initial = [
        ['hq', 0, 0, 0],
        ['farm', 10, 0, 0],
        ['farm', 20, 0, 0],
        ['sawmill', 10, 5, 0],
        ['sawmill', 20, 5, 0],
        ['ironmine', 15, 10, 0],
        ['wall', 30, 0, 0],
    ];
    $stmt = $db->prepare(
        "INSERT INTO city_buildings
         (player_id, building_type, level, position_x, position_y, position_z, state, created_at)
         VALUES (?, ?, 1, ?, ?, ?, 'completed', datetime('now'))");
    foreach ($initial as $b) {
        $stmt->execute([$player_id, $b[0], $b[1], $b[2], $b[3]]);
    }

    $stmt = $db->prepare(
        "INSERT OR IGNORE INTO heroes (player_id, template_id, level, exp, star, state, created_at)
         VALUES (?, ?, 1, 0, 1, 'idle', datetime('now'))");
    foreach ([1, 2, 3] as $tid) {
        $stmt->execute([$player_id, $tid]);
    }

    $stmt = $db->prepare(
        "INSERT INTO audit_log (player_id, action, details) VALUES (?, 'register', ?)");
    $stmt->execute([$player_id, "account=$account_id user=$username"]);

    $db->exec("COMMIT");

    echo json_encode([
        'code' => 200,
        'msg' => 'Account created',
        'data' => [
            'account_id' => (int)$account_id,
            'player_id' => (int)$player_id,
            'player_name' => $player_name
        ]
    ]);

} catch (Exception $e) {
    if (isset($db) && $db->inTransaction()) {
        $db->exec("ROLLBACK");
    }
    error_log('register.php: ' . $e->getMessage());
    echo json_encode(['code' => 500, 'msg' => 'Server error']);
}
