# ADR 003: Model zdarzeniowy `turn_events` dla Human-in-the-loop i statystyk

- **Status**: Zaakceptowane
- **Data**: 2026-11-28

## Kontekst

Podczas dynamicznej gry przy stole często zdarzają się sytuacje sporne (np. upłynął czas, ale zespół zdążył odpowiedzieć, albo prezentujący kliknął błędny przycisk). System musi pozwalać na swobodną korektę każdego hasła w turze oraz cofanie się do poprzedniej tury (nawet z ekranu podsumowania rundy), jednocześnie zachowując spójną punktację, talię pozostałych haseł oraz rzetelne statystyki po grze.

## Decyzja

Zrezygnowano z trzymania zmutowalnej tablicy `entries_left` oraz ręcznie inkrementowanych liczników punktów. Jedynym źródłem prawdy jest tabela **`turn_events`**:
- `initial_outcome` zapisuje niezmiennie pierwotny przebieg na żywo (`GUESSED`, `SKIPPED`, `TIMEOUT`),
- `final_outcome` odzwierciedla wynik po ewentualnych korektach human-in-the-loop,
- `turn_corrections` rejestruje audyt każdej zmiany,
- punkty rundy i pozostałe hasła są wyliczane relacyjnie z `final_outcome = 'GUESSED'`.

## Konsekwencje

- Korekty w podsumowaniu tury oraz ponowne otwieranie poprzedniej tury nigdy nie rozsynchronizują punktów ani pozostałej puli haseł.
- Odznaczenie ostatniego hasła na ekranie podsumowania rundy naturalnie zwraca je do puli i cofa pokój do fazy `PLAYING`.
- Zapis `initial_outcome`, `duration_ms` i `author_player_id` natychmiast zasila rozbudowane wizualizacje po rozgrywce.
