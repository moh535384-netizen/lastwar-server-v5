# UNVERIFIED Features

These features are NOT implemented or NOT tested against real client data.
Do NOT consider the game playable until these are resolved.

## UNVERIFIED — Game Data

All values in `server/handlers/city_handler.py` `BUILDING_CONFIG` are
**placeholder estimates**, not extracted from real game files:

- HQ1–HQ30 costs, times, unlock conditions — UNVERIFIED
- Farm/Sawmill/IronMine production rates — UNVERIFIED
- Barracks/Wall costs — UNVERIFIED
- Hero templates, levels, stars, skills — UNVERIFIED
- Technology tree — NOT IMPLEMENTED
- Drone system — NOT IMPLEMENTED
- Trucks, Aviation — NOT IMPLEMENTED
- Zombie types, rewards — NOT IMPLEMENTED
- World map, cities, capital — NOT IMPLEMENTED
- Seasons, events — NOT IMPLEMENTED
- Skins — NOT IMPLEMENTED

## UNVERIFIED — Protocol

- SFS2X decoder/encoder: round-trip tested internally, NOT validated
  against real PCAP frames from the APK
- Command names (`init`, `build`, `upgrade`, etc.): guessed from handler
  design, NOT confirmed from Lua scripts or PCAP
- Field names in SFS messages: may not match what the APK expects
- Push message format: UNVERIFIED

## UNVERIFIED — Client Compatibility

- APK has NOT been tested against this server
- No logcat, no PCAP from live session, no screenshot evidence
- Login flow may not match APK's expected response format
- init message may be missing fields the APK requires

## UNVERIFIED — Payment

- No payment integration
- No sandbox mode
- No webhook handling
- No entitlement system

## What IS verified

- SFS2X protocol round-trip: 6 tests PASS
- Database migrations: idempotent, 14 tables created
- Register creates full player profile atomically: tested
- Login + token: tested
- Token survives server restart: tested
- Idempotency blocks duplicate commands: tested
- Build with position collision check: tested
- Shop purchase with daily limit + idempotency: tested
- Backup with SHA-256 verification: tested
- Corrupted backup fails restore: tested
- Server restart preserves all player data: tested
