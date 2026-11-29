# ADR 002: Migracja frontendu z Angular 8 na React 19 + Vite

- **Status**: Zaakceptowane
- **Data**: 2026-11-28

## Kontekst

Poprzedni frontend działał na Angular 8 (2019 r., Node 10, Angular Material 8, `tslint`, `protractor`), co utrudniało budowanie na nowoczesnym Node 24 i w kontenerze Docker. Angular Material był wykorzystywany jedynie do dwóch selektów i jednego okna potwierdzenia.

## Decyzja

Przepisano frontend na **React 19 + Vite + TypeScript** w katalogu `frontend/`, zachowując **wiernie oryginalną warstwę wizualną** (`global.css` przeniesiony z `src/styles.scss`, klepsydrę `hourglass.svg`, tłumaczenia PL/EN oraz brak sztywnych zasad rund w UI).

Komponenty Material zastąpiono nowoczesnymi prymitywami webowymi:
- natywny `<dialog>` z `showModal()` i blokadą łańcuchowania scrolla (`overscroll-behavior: contain`),
- stylowany natywny `<select>` (z progresywnym `appearance: base-select`),
- semantyczna responsywna tabela wyników (`<thead>`, `<tbody>`, `<tfoot>`, sticky headers).

## Konsekwencje

- Błyskawiczny build (`< 1 s`, paczka JS ~106 KB gzip, CSS ~2.8 KB gzip).
- Prostsze utrzymanie i naturalna synchronizacja fazy ekranu na podstawie stanu SSE z backendu.
