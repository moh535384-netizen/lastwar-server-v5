# Implementation Status

## Verified Features (tested with pytest)

| Feature | Test | Status |
|---------|------|--------|
| SFS2X protocol round-trip (simple) | test_simple | PASS |
| SFS2X protocol round-trip (nested) | test_nested | PASS |
| SFS2X protocol (fragmented TCP) | test_fragmented | PASS |
| SFS2X protocol (multiple packets) | test_multiple | PASS |
| SFS2X protocol (all 18 types) | test_all_types | PASS |
| SFS2X protocol (compression) | test_compressed | PASS |
| Migration creates all 14 tables | test_migration_creates_all_tables | PASS |
| Migration is idempotent | test_migration_is_idempotent | PASS |
| Register creates full profile | test_register_creates_full_player_profile | PASS |
| Register + login | test_register_and_login | PASS |
| Wrong password rejected | test_login_wrong_password | PASS |
| Duplicate username rejected | test_duplicate_username | PASS |
| Duplicate player name rejected | test_duplicate_player_name | PASS |
| Token survives restart | test_token_survives_restart | PASS |
| Full cycle (register→login→token→restart→verify) | test_full_cycle_register_login_token_restart_init | PASS |
| Idempotency blocks duplicate | test_idempotency_blocks_duplicate_command | PASS |
| Idempotency per-player | test_idempotency_different_players | PASS |
| Resource persistence | test_resource_persistence | PASS |
| Build + idempotency | test_build_and_upgrade | PASS |
| Position collision blocked | test_position_collision | PASS |
| Backup + restore | test_backup_and_restore | PASS |
| Corrupted backup fails | test_backup_corrupted_sha_fails | PASS |
| Restart preserves all data | test_restart_preserves_all_data | PASS |
| Shop buy + idempotency | test_shop_buy_and_idempotency | PASS |

**Total: 24 tests**

## UNVERIFIED Features (see UNVERIFIED_FEATURES.md)

- Real game data tables (HQ1-30, costs, times, unlock conditions)
- APK client compatibility
- PCAP protocol validation
- Combat resolution
- Technology, drone, trucks, aviation
- Zombie system, world map, seasons
- Payment integration

## Percentage

- Protocol implementation: ~30% (encoder/decoder done, not validated against APK)
- Game logic: ~15% (basic build/upgrade/shop, no combat/tech/zombies)
- Data accuracy: ~5% (all values are placeholders)
- Client compatibility: 0% (never tested)
- Overall: ~15% of a playable game
