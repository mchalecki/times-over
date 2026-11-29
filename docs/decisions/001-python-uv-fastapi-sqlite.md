# ADR 001: Backend w Python 3.15 + `uv` + FastAPI + SQLite WAL

- **Status**: Zaakceptowane
- **Data**: 2026-11-28

## Kontekst

Potrzebujemy lekkiego backendu dla gry imprezowej działającej jako pojedyncza aplikacja na Coolify, z trwałą bazą danych odporną na odświeżanie przeglądarek oraz prostym utrzymaniem.

## Decyzja

1. **Python 3.15** zarządzany przez **`uv`** (`requires-python = ">=3.15"`, `.python-version = 3.15`, obraz `python:3.15-slim`).
2. **FastAPI + Pydantic v2 + Uvicorn (`uvloop`, `httptools`)** — jawne zależności bez `watchfiles` (brak koła binarnego `cp315` w momencie wdrożenia), dzięki czemu build w Dockerze jest w 100% binarny bez narzędzi C++/Rust.
3. **Stdlib `sqlite3` w trybie WAL** + lekkie numerowane migracje SQL (`migrations/001_initial.sql`, tabela `schema_migrations`) zamiast PostgreSQL czy ciężkiego ORM/Alembica.

## Konsekwencje

- Bardzo lekki kontener i zużycie RAM (~50–80 MB), brak dodatkowej bazy do utrzymania na Coolify.
- Prosty, czytelny SQL ułatwiający agregacje statystyczne po rozgrywce.
- Ograniczenie do 1 procesu (`--workers 1`), co w pełni wystarcza dla skali prywatnego serwera imprezowego.
