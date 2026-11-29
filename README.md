# Time’s Over

Imprezowa gra słowna w stylu *Time’s Up!* w architekturze **multi-device frontend + backend** z trwałą bazą SQLite, synchronizacją na żywo (SSE), korektami human-in-the-loop oraz ekranem statystyk po grze.

## Najważniejsze cechy

- **Bez kont i logowania**: gracze dołączają do pokoju 4-znakowym kodem, linkiem lub kodem QR, wpisując jedynie jak chcą się przedstawiać. Odświeżenie przeglądarki natychmiast przywraca sesję.
- **Każdy wpisuje hasła ze swojego telefonu**: hasła zapisywane są w SQLite razem z autorem (`author_player_id`), bez ujawniania cudzych haseł.
- **Tryb hybrydowy**: podczas gry można przekazywać jeden telefon z rąk do rąk **lub** przejmować kolejne tury na telefonie aktualnie prezentującej osoby. Tajne hasło trafia wyłącznie na ekran prezentującego (zero spoilerów u pozostałych graczy).
- **Brak sztywnych zasad rund w UI**: aplikacja nie narzuca treści zasad poszczególnych rund — rundy pozostają uniwersalne (`Runda 1`, `Runda 2`, `Runda 3`…).
- **Human-in-the-loop**: pełna elastyczność korygowania wyników każdego hasła w podsumowaniu tury oraz przez przycisk **Popraw poprzednią turę** (również na ekranie podsumowania rundy przed startem kolejnej).
- **Statystyki i wizualizacje po grze**: najtrudniejsze hasła (skipy i timeouty), czyje hasła były najtrudniejsze, najszybsze odgadnięcia, tempo rund, statystyki prezentujących oraz eksport JSON.
- **Pojedynczy kontener pod Coolify**: FastAPI (Python 3.15 + `uv`) serwuje jednocześnie API/SSE oraz zbudowany frontend React + Vite, z jednym wolumenem `/data` na bazę SQLite.

## Struktura monorepo

```text
times-over/
├── backend/                  # Python 3.15 + uv + FastAPI + SQLite WAL + SSE
│   └── README.md             # Dokumentacja backendu
├── frontend/                 # React 19 + Vite + TypeScript (PL/EN)
│   └── README.md             # Dokumentacja frontendu
├── docs/                     # Koncept gry, architektura, API, Coolify, ADR-y
├── AGENTS.md                 # Wytyczne dla agentów AI
├── Dockerfile                # Wielostopniowy obraz produkcyjny (Node 24 -> Python 3.15)
├── docker-compose.yml        # Gotowy plik deploymentu dla Coolify
├── docker-compose.local.yml  # Override z portem 8080:8080 do testów lokalnych
└── Makefile                  # Skróty komend dev/build/test/lint
```

## Szybki start lokalny

Wymagania: [`uv`](https://docs.astral.sh/uv/) (Python 3.15 pobierze się automatycznie) oraz Node.js 20+.

```bash
# 1. Instalacja zależności
make install

# 2. Terminal 1 — backend (http://127.0.0.1:8080)
make dev-backend

# 3. Terminal 2 — frontend z proxy /api (http://localhost:5173)
make dev-frontend
```

## Testy i linting

```bash
make lint
make test
make build
```

## Deployment na Coolify

Repozytorium jest gotowe do wdrożenia na Coolify zarówno przez **Docker Compose** (`docker-compose.yml`), jak i przez **Dockerfile** (`Dockerfile`). Wystarczy:
1. Wskazać repozytorium w Coolify i wybrać **Docker Compose** (port aplikacji `8080`).
2. Upewnić się, że wolumen `times_over_data` jest zamontowany pod `/data` (zdefiniowany już w `docker-compose.yml`).

Szczegółowa instrukcja (w tym kopie zapasowe SQLite i obsługa SSE pod Traefikiem): [docs/deployment-coolify.md](docs/deployment-coolify.md).

## Dokumentacja

- [backend/README.md](backend/README.md) — backend Python 3.15 / `uv` / SQLite
- [frontend/README.md](frontend/README.md) — frontend React / Vite / i18n / design system
- [docs/README.md](docs/README.md) — spis dokumentacji gry, architektury, API i decyzji (ADR)
- [AGENTS.md](AGENTS.md) — instrukcje i niezmienniki dla agentów AI
