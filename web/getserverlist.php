<?php
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');

$server_ip = getenv('LW_PUBLIC_IP') ?: '127.0.0.1';

echo json_encode([
    'code' => 200,
    'msg' => 'success',
    'data' => [
        'server_list' => [[
            'id' => 1,
            'name' => 'Last War - Private Server',
            'host' => $server_ip,
            'port' => 40133,
            'ws_port' => 50133,
            'status' => 'online',
            'load' => 0.05,
            'version' => '5.0.0'
        ]],
        'notice' => [
            'title' => 'Welcome',
            'content' => 'Private server v5.0 running.',
            'version' => '5.0.0'
        ]
    ]
]);
