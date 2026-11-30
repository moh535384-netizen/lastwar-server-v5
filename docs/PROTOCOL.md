# Protocol Documentation

## SFS2X Binary Format

### Packet framing
```
[0x80] [len_hi] [len_lo] [body...]
```
- `0x80`: magic byte
- `len`: 2-byte big-endian length of body

### Body structure
```
[compressed:1]
```
If `compressed == 1`:
```
[compressed:1] [decompressed_size:4] [zlib_data...]
```
If `compressed == 0`:
```
[compressed:1] [controller_id:1] [action_id:1] [params]
```

### Params (SFSObject)
```
[type:1]  # 0x11 (17) for SFS_OBJECT, 0x00 for NULL
[key_count:1]
For each key-value pair:
  [key_len:1] [key_bytes] [type:1] [value...]
```

### Data types

| Code | Type | Size |
|------|------|------|
| 0 | NULL | 0 |
| 1 | BOOL | 1 |
| 2 | BYTE | 1 |
| 3 | SHORT | 2 |
| 4 | INT | 4 |
| 5 | LONG | 8 |
| 6 | FLOAT | 4 |
| 7 | DOUBLE | 8 |
| 8 | UTF_STRING | 2 + len |
| 9 | BOOL_ARRAY | 2 + n |
| 10 | BYTE_ARRAY | 2 + n |
| 11 | SHORT_ARRAY | 2 + n*2 |
| 12 | INT_ARRAY | 2 + n*4 |
| 13 | LONG_ARRAY | 2 + n*8 |
| 14 | FLOAT_ARRAY | 2 + n*4 |
| 15 | DOUBLE_ARRAY | 2 + n*8 |
| 16 | UTF_STRING_ARRAY | 2 + sum(2+len) |
| 17 | SFS_OBJECT | variable |
| 18 | SFS_ARRAY | 2 + variable |

## Controllers

| ID | Name | Purpose |
|----|------|---------|
| 0 | System | Login, logout |
| 1 | Extension | Game commands |

## Game Commands (extension controller)

Every command includes `c` (command name) and optionally `cmdId` (idempotency key).

### UNVERIFIED — not confirmed against APK PCAP

| Command | Direction | Request Fields | Response Fields |
|---------|-----------|----------------|-----------------|
| `init` | C→S | a | player, resources, buildings[], heroes[], marches[] |
| `build` | C→S | type, x, y, z, cmdId | id, type, x, y, z, level, state, finishTime |
| `upgrade` | C→S | id, cmdId | id, newLevel, state, finishTime |
| `speedup` | C→S | id, cmdId | id, level |
| `march` | C→S | tx, ty, type, troops, cmdId | id, tx, ty, state, arriveTime |
| `recall` | C→S | id, cmdId | id, state |
| `hero.data` | C→S | — | list[] |
| `hero.levelup` | C→S | id, cmdId | id, newLevel |
| `resource.info` | C→S | — | wood, food, iron, gold, gems |
| `shop.list` | C→S | — | items[] |
| `shop.buy` | C→S | itemId, cmdId | itemId |
| `alliance.create` | C→S | name, tag | id, name, tag |
| `alliance.join` | C→S | id | id |
| `alliance.info` | C→S | id (optional) | id, name, tag, memberCount, maxMembers, level |
| `alliance.quit` | C→S | — | — |

## Push messages (server → client)

| Command | Trigger | Fields |
|---------|---------|--------|
| `push.resource.info` | after any resource change | wood, food, iron, gold, gems |
| `push.building.complete` | game loop detects finish | id, level |
| `push.march.arrive` | game loop detects arrival | id, state (NEW state) |

## Authentication flow

```
1. HTTP POST /register.php → account + player + resources + 7 buildings + 3 heroes
2. HTTP POST /login.php → token (stored in persistent_sessions table)
3. TCP connect port 40133
4. Send system message (controller=0, action=1) with tk=<token>
   OR un/pw credentials
5. Server validates against persistent_sessions (SQLite)
6. Server sends login.success with playerId + token
7. Client sends init (extension controller)
8. Server sends full state (player, resources, buildings, heroes, marches)
```

## Known limitations

- BUILDING_CONFIG values are UNVERIFIED placeholders
- Command names and field names are UNVERIFIED against real APK
- March combat resolution is simplified (no troop calculations)
- Client compatibility NOT tested
