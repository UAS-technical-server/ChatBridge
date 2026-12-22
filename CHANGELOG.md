# Changelog

## 2.11.0

- Restore command-driven `!!qq` and `!!mc` forwarding in OneBot v11.
- Configure MC -> QQ and QQ -> MC independently as command-driven or
  automatic forwarding.
- Strip forwarding command prefixes before sending and migrate the legacy
  single `forward_all_messages` switch to command mode.

## 2.10.0

- Require Python 3.10+ and test Python 3.10, 3.12 and 3.14.
- Upgrade to MCDR 2.16.3 and plugin metadata schema v1.
- Add a OneBot v11 reverse WebSocket adapter for LLBOT.
- Add OneBot authentication, group allowlisting, command handling,
  message conversion, long-message splitting and loop prevention.
- Bound encrypted packet frames to 1 MiB.
- Remove credentials from CLI and authentication-failure logs.
- Prevent overlapping client starts while a failed connection thread is
  shutting down.
- Fix custom packet routing.
- Update container builds to Python 3.12 and GHCR-oriented workflow defaults.
