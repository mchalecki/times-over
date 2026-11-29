# Time’s Over — Frontend

Lekka aplikacja kliencka (SPA) w **React 19 + Vite + TypeScript**, zaprojektowana pod telefony (mobile-first) z wiernym zachowaniem oryginalnej estetyki kart, ciepłych teł i grubych obrysów Time’s Over.

## Wymagania

- Node.js `>= 20` (zalecane `24`)
- npm

## Uruchomienie lokalne

Upewnij się, że backend działa na `http://127.0.0.1:8080`, a następnie uruchom Vite:

```bash
cd frontend
npm install
npm run dev
```

Aplikacja uruchomi się pod `http://localhost:5173` z automatycznym proxy `/api` → `http://127.0.0.1:8080`.

## Build i testy

```bash
cd frontend
npm run build     # tsc -b && vite build -> frontend/dist/
npm test          # vitest run
```

## Struktura katalogów

```text
frontend/
├── public/
│   ├── favicon.ico
│   └── assets/hourglass.svg        # Oryginalna ikona klepsydry
└── src/
    ├── App.tsx                     # Routing (/, /settings, /room/:code)
    ├── api/
    │   ├── client.ts               # Typowany klient REST + nagłówek X-Player-Token
    │   ├── storage.ts              # Trwałe sesje per pokój w localStorage
    │   └── useRoomStream.ts        # Hook SSE z reconnectem i resyncem po uśpieniu
    ├── i18n/
    │   ├── pl.json                 # Domyślny język polski
    │   ├── en.json                 # Język angielski
    │   └── I18nContext.tsx
    ├── styles/
    │   └── global.css              # Design system (karty, tła per faza, dialog, select)
    ├── components/                 # BrandHeader, ConfirmDialog, SettingsForm, RoomShareCard (QR)
    └── pages/                      # Home, LocalSettings, JoinRoom, Room, Lobby, TeamSetup, Game, Scoreboard, Stats
```

## Tłumaczenia (i18n)

Aplikacja startuje po polsku (`pl.json`) z możliwością przełączenia na angielski (`en.json`) w ustawieniach.

Aby dodać kolejny język:
1. Skopiuj `src/i18n/pl.json`, przetłumacz wartości zachowując klucze i placeholdery (`{{number}}`, `{{team}}`), ustaw `languageName`.
2. Zarejestruj nowy plik w obiekcie `catalogs` w `src/i18n/I18nContext.tsx`.

## Zasady projektowe UI

- **Brak sztywnych zasad rund**: etykiety pozostają ogólne (`Runda 1`, `Runda 2`, `Runda 3`), bo grupy grają według własnych wariantów.
- **Spójność wizualna**: zachowano paletę kolorów (`#f6f1e5`, `#bde0c9`, `#ffb79f`, `#243147`, `#23283e`), typografię (`DejaVu Serif` / `DejaVu Sans Mono` / `Open Sans`) oraz natywne elementy HTML (`<dialog>`, `<select>`, semantyczne `<table>`) bez ciężkich frameworków UI.
