# ADR 005: Natychmiastowy rewanż, zarządzanie hostem, wykrywanie bliskich duplikatów i punkty rozszerzeń

- **Status**: Zaakceptowane
- **Data**: 2026-11-28

## Kontekst

Po uruchomieniu pierwszej wersji multi-device zidentyfikowano 5 praktycznych obszarów poprawiających przebieg gry przy stole:
1. Konieczność ponownego skanowania QR i wpisywania nicków przy kolejnej grze w tej samej grupie.
2. Ryzyko zablokowania pokoju, gdy telefon hosta się rozładuje lub straci sesję, oraz obecność zdublowanych graczy („duchów”) w lobby.
3. Literówki i bliskie duplikaty haseł (np. *Adam Małysz* vs *Małysza*, *Harri Poter* vs *Harry Potter*), które przechodziły przez proste porównanie dokładne.
4. Brak sygnałów dźwiękowych/haptycznych i wygaszanie ekranu telefonu w trakcie aktywnej tury.
5. Wykorzystanie zebranej telemetrii `turn_events` do generowania zabawnych nagród wieczoru i gotowego podsumowania do wysłania znajomym.

Jednocześnie w przyszłości planowane są funkcje oparte o klucz LLM (semantyczne wykrywanie duplikatów, generowanie ilustracji do haseł — docelowo z ochroną przed publicznym nadużyciem tokenów) oraz wybieranie/ocenianie haseł z poprzednich gier.

## Decyzja

1. **Natychmiastowy rewanż (`POST /api/rooms/{code}/rematch`, migracja `002_rematch_and_host_tools.sql`)**:
   - Dodano kolumny `rooms.parent_room_id` oraz `rooms.rematch_room_code`.
   - Rewanż tworzy powiązany pokój w fazie `LOBBY`, klonuje drużyny oraz wszystkich graczy z **zachowaniem ich `token_hash`** — dzięki czemu podłączone przez SSE telefony automatycznie przenoszą się do nowego pokoju bez ponownego skanowania QR ani wpisywania imion, przy jednoczesnym zachowaniu linku do statystyk poprzedniej gry (`?stay=1`).
2. **Transfer hosta, awaryjne przejęcie i wyrzucanie z lobby**:
   - Host może w dowolnej fazie przekazać rolę (`POST .../make-host`), a w fazach przedstartowych usunąć gracza-ducha (`DELETE .../players/{id}`).
   - Jeśli host nie daje oznak aktywności przez ≥ `HOST_STALE_SECONDS` (domyślnie 90 s), dowolny gracz może awaryjnie przejąć rolę hosta (`POST .../claim-host`).
3. **Wymienny interfejs `DuplicateDetector` i anty-spoilerowe korekty literówek**:
   - Wydzielono protokół `DuplicateDetector` (`services/duplicate_detector.py`) z domyślną deterministyczną implementacją `FuzzyDuplicateDetector` (usuwanie znaków diakrytycznych w tym `ł→l`, dopasowanie rdzeni/tokenów, `SequenceMatcher`).
   - Przy `NEAR_DUPLICATE_ENTRY` backend zwraca `409` **bez ujawniania treści istniejącego hasła**, a klient może jawnie wysłać `allowSimilar: true`.
   - Edycja literówki (`PATCH .../entries/{id}`) oraz usunięcie duplikatu z dalszych rund (`POST .../entries/{id}/remove`) w trakcie rozgrywki są dostępne dla hosta **wyłącznie dla haseł już ujawnionych w `turn_events`** (`403 ENTRY_NOT_REVEALED` dla niepokazanych haseł).
4. **Dźwięki, wibracje i Screen Wake Lock**:
   - Czysty syntezator Web Audio API (`frontend/src/utils/feedback.ts`) bez plików MP3 (tiknięcia ostatnich 5 s, wyraźny buzzer po czasie, sygnały Guess/Skip, przełącznik wyciszenia w `localStorage`), wibracje (`navigator.vibrate`) oraz `useWakeLock` podczas `TurnStatus.ACTIVE`.
5. **Nagrody wieczoru i udostępnianie podsumowania**:
   - `StatsService` wylicza `awards` (`NIGHTMARE_MAKER`, `UNSTOPPABLE_WORD`, `LIGHTNING_ROUND`, `SHARPSHOOTER`, `TABLE_LAWYER`), a frontend udostępnia przycisk Web Share API z automatycznym fallbackiem do schowka.

## Punkty rozszerzeń na przyszłość

- **LLM Duplicate Detector & Image Generation**: przyszła implementacja z kluczem API (chroniona np. zmienną środowiskową/PIN-em pokoju, aby nie udostępniać publicznie płatnych tokenów) może podpiąć się bezpośrednio pod protokół `DuplicateDetector` oraz opcjonalną kolumnę `entries.image_url`.
- **Historia i oceny haseł**: powiązanie pokoi przez `parent_room_id` oraz znormalizowane `entries.normalized_text` z `author_player_id` tworzą gotową bazę pod przyszłą tabelę `entry_ratings` i losowanie ulubionych haseł z archiwum.
