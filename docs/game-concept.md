# Koncept gry Time’s Over

## Geneza i zmiana paradygmatu

**Time’s Over** to imprezowa gra słowna oparta na mechanice znanej z *Time’s Up!*. W pierwszej wersji aplikacja była czysto przeglądarkowa (Angular 8 + `localStorage` + stan tury w pamięci RAM), przez co:
- wszystkie hasła musiały być wpisywane po kolei na jednym telefonie,
- przypadkowe odświeżenie przeglądarki kasowało trwającą grę,
- nie było informacji o autorach haseł ani statystyk po zakończeniu zabawy.

Wersja **2.0** zachowuje szybki, bezproblemowy klimat gry przy stole, ale przenosi stan i pulę haseł na serwer z bazą SQLite.

## Jak wygląda rozgrywka

1. **Tworzenie pokoju i dołączanie bez kont**
   - Jedna osoba (Host) zakłada pokój podając swój nick i otrzymuje krótki 4-znakowy kod (np. `K7MP`), link oraz kod QR.
   - Pozostali gracze otwierają link lub wpisują kod na swoich telefonach i podają wyłącznie jak chcą się przedstawiać — bez rejestracji, e-maila i haseł.
   - Token sesyjny zapisuje się w `localStorage` telefonu per pokój, więc odświeżenie strony lub zablokowanie ekranu natychmiast przywraca gracza do bieżącej fazy.

2. **Zbieranie haseł równolegle (`LOBBY`)**
   - Każdy uczestnik wpisuje własne hasła (domyślna podpowiedź to 3 hasła na osobę, konfigurowalna przez hosta — nigdy nie blokuje dodania mniej lub więcej).
   - Na żywo widać listę graczy i ile haseł każdy już dodał, ale **nikt nie widzi treści haseł innych osób**.
   - Każdy gracz może usunąć własne hasło (np. literówkę) przed startem gry.
   - Polityka duplikatów: *Nie zezwalaj* (odrzuca powtórzenie natychmiast) albo *Usuń powtórzenia przed grą* (cicho deduplikuje przy starcie bez zdradzania, co wpisał ktoś inny).

3. **Drużyny (`TEAMS`)**
   - Domyślnie 2 drużyny (konfigurowalne od 2 do 12).
   - Host może nazwać drużyny oraz opcjonalnie przypisać lub wylosować graczy do składów — ale przypisanie nie jest wymagane, jeśli grupa woli klasycznie podawać jeden telefon.

4. **Rundy i tryb hybrydowy (`PLAYING` → `ROUND_SUMMARY`)**
   - Gra toczy się przez określoną liczbę rund (domyślnie 3) na tej samej puli haseł (typowo: opis słowny → jedno słowo → kalambury, jednak **zasady rund nie są wpisane na sztywno we frontendzie**, więc każda grupa może grać według własnych ustaleń).
   - Na ekranie gotowości drużyny przycisk **Zaczynamy** działa w trybie hybrydowym: może go kliknąć prezentujący na własnym telefonie **albo** można cały czas przekazywać jeden telefon.
   - Tajne hasło trafia wyłącznie na urządzenie aktywnego prezentującego. Pozostałe telefony widzą na żywo kto gra, odliczanie czasu i liczbę pozostałych haseł.
   - W razie rozładowania lub zablokowania telefonu prezentującego host może awaryjnie kliknąć **Przejmij turę (Host)** albo **Zakończ turę teraz**.

5. **Warstwa Human-in-the-loop**
   - Rozgrywka przy stole jest szybka — często czas mija ułamek sekundy przed/po prawidłowej odpowiedzi publiczności albo prezentujący pomyli przycisk.
   - Po każdej turze pojawia się ekran podsumowania wszystkich pokazanych haseł, gdzie prezentujący lub host może jednym kliknięciem przełączyć dowolne hasło między `✓ Odgadnięte` a `× Pominięte`.
   - Przed rozpoczęciem kolejnej tury **oraz** na ekranie podsumowania rundy dostępny jest przycisk **Popraw poprzednią turę / Popraw ostatnią turę**. Cofnięcie i zmiana statusu automatycznie przelicza punkty i (jeśli odznaczono ostatnie hasło) zwraca je z powrotem do puli tej rundy.

6. **Statystyki po grze (`FINISHED`)**
   - Po ostatniej rundzie aplikacja wyświetla podium, tabelę wyników, ranking najtrudniejszych haseł (z autorem i liczbą pominięć/timeoutów), zestawienie *„Czyje hasła były najtrudniejsze?”*, najszybsze odgadnięcia, porównanie tempa rund, statystyki prezentujących oraz możliwość pobrania surowego pliku JSON.
