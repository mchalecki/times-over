# ADR 004: Server-Sent Events (SSE) z viewer-scoped snapshots

- **Status**: Zaakceptowane
- **Data**: 2026-11-28

## Kontekst

Gra wielourządzeniowa wymaga natychmiastowej synchronizacji stanu między telefonami (lista haseł w lobby, aktywna tura, koniec czasu, korekty) przy jednoczesnej gwarancji, że tajne hasło nigdy nie trafi na telefon innego gracza niż aktualny prezentujący.

## Decyzja

Wybrano **jednokierunkowy SSE (`GET /api/rooms/{code}/stream`)** dla pushowania zmian z serwera w połączeniu ze zwykłymi wywołaniami **REST** dla akcji graczy:
- Każda zmiana stanu wywołuje `RealtimeService.broadcast_room(room_id)`, który dla każdego subskrybenta generuje osobny, odfiltrowany `RoomSnapshot`.
- `activeTurn.currentEntry` jest obecne wyłącznie w snapshocie dla `presenter_player_id`.
- Połączenie SSE działa po zwykłym HTTP/1.1 i HTTP/2 przez Traefik w Coolify (z nagłówkiem `X-Accel-Buffering: no` i heartbeatem co 15 s) oraz korzysta z natywnego `EventSource` i ponownego pobrania stanu po `visibilitychange` na telefonach.

## Konsekwencje

- Brak ciężkich bibliotek WebSocket/Socket.IO po obu stronach.
- Silna gwarancja anti-spoiler wymuszona po stronie serwera.
- Odporność na usypianie kart w mobilnych przeglądarkach (natychmiastowa resynchronizacja po powrocie do karty).
