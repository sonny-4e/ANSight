# Program do badania (srodowisko) – jak zmieniać kod

Program prowadzi osobę badaną przez **kalibrację** i **test główny**, a przy tym zapisuje, kiedy co się działo i jakie były odpowiedzi. Oba przebiegi są **zapisane w kodzie**, w pliku `src/model/study.py`. W programie nie ma już ekranu do układania etapów (Settings).

Wygląd jest wzorowany na StressInduction, ale ma ciemne tło, bo jasność ekranu zmienia średnicę źrenicy:
- przed każdym etapem: „Etap 2 z 8”, nazwa, czas trwania, numerowana instrukcja w ramce i minimalny wynik,
- w trakcie zadania: pasek z etapem i numerem próby, czerwony zegar „Zostało czasu” i czerwony procent poprawnych,
- na końcu testu: wyniki etapów na zielono lub czerwono, a potem wyjaśnienie, że ranking i komunikaty były fałszywe.

## Uruchomienie

```
cd srodowisko
python main.py
```

Potrzebne biblioteki: `PyQt5`, `pywin32`, `pymediainfo`. Filmy, muzyka i obrazki nie są w gicie, więc trzeba je skopiować ze wspólnego dysku (ścieżki są w `study.py` i `builtin_tasks.py`). Jeśli filmu brakuje, przez ten sam czas program pokazuje kropkę na ekranie. Dzięki temu da się go testować bez plików.

## Jak wygląda badanie

1. Na ekranie startowym prowadzący wpisuje kod osoby (P01…), płeć, wiek i dominującą rękę.
2. Klika **Kalibracja**. Program przechodzi etapy z listy `CALIBRATION`, a badany zaczyna każdy etap SPACJĄ.
3. Klika **Test główny**. Program przechodzi etapy z listy `MAIN_TEST`, a na końcu pokazuje wyniki i wyjaśnienie.

Klawisze prowadzącego:
- **Esc w trakcie zadania** – pomija zadanie i zapisuje `aborted`,
- **Esc dwa razy na ekranie etapu** – przerywa całe badanie,
- **Esc na ekranie końcowym** – powrót do ekranu startowego.

## Gdzie są wyniki

Każda osoba ma własny folder (poza gitem): `resources/wyniki/<kod>_<data>_<godzina>/`

| Plik | Co zawiera |
| --- | --- |
| `ankieta.csv` | kod, płeć, wiek, ręka |
| `etapy.csv` | jeden wiersz na etap: część (`kalibracja` / `test`), numer, nazwa, etykieta (`relax` / `load` / `stress`), początek i koniec (`epoch_ms`), wynik w %, próg, czy przerwany |
| `trials.csv` | każde zdarzenie i próba z dokładnym czasem; kolumny `part`, `stage`, `stage_name` i `label` mówią, do którego etapu należy wiersz |

Do łączenia z EKG i okularami używamy `epoch_ms`, czyli czasu komputera w ms od 1970.

## Z czego składa się kod

```
srodowisko/
├── main.py                        start programu
└── src/
    ├── controller.py              łączy ekran startowy z oknem sesji
    ├── model/
    │   ├── study.py               PRZEBIEG BADANIA: etapy kalibracji i testu głównego, teksty instrukcji
    │   ├── builtin_tasks.py       ZADANIA: rodzaje, parametry domyślne, warianty (VARIANTS)
    │   └── results.py             folder wyników osoby, ankieta.csv, etapy.csv
    └── view/
        ├── welcome_page.py        ekran startowy: ankieta + przyciski Kalibracja i Test główny
        ├── session_window.py      prowadzi etapy: ekran etapu, zadania, podsumowanie, wyjaśnienie
        └── measurement_page_components/
            ├── builtin_task_widget.py   WYKONANIE zadań (relaks, N-back, Stroop, PASAT, kropka), zapis trials.csv
            ├── squares_task_widget.py   uciekające kwadraty (mysz) – dziedziczy po BuiltinTaskWidget
            ├── reading_task_widget.py   tekst z reklamami – dziedziczy po BuiltinTaskWidget
            └── video_widget.py          filmy
```

Treści zadania z tekstem są w `resources/teksty/`: `tekst.txt` (akapity oddzielone pustą linią) i `reklamy.txt` (reklamy oddzielone pustą linią, pierwsza linia to nagłówek). Na razie są przykładowe. Podmienia się je bez zmian w kodzie.

Nieużywane pliki ze starej wersji: `settings_page.py`, `measurement_page.py`, `calibration_window.py`, `configuration_settings.py`, `database.db` i `settings_page_components`. Można je usunąć.

## Jak zmienić przebieg badania

Wszystko jest w `src/model/study.py`. Każdy etap to słownik:

```python
{
    "title": "Litery – wersja szybka",          # nazwa na ekranie
    "label": "stress",                          # relax / load / stress – etykieta do danych uczących
    "points": [                                 # instrukcja, każdy punkt osobno (numerowana lista)
        "Litery będą pojawiać się szybciej.",
        "Naciśnij SPACJĘ, gdy litera jest taka sama jak litera sprzed DWÓCH liter.",
    ],
    "threshold": 90,                            # (opcjonalnie) minimalny wynik w %
    "items": ["N-back 2 szybki z zegarem (3 min)"],   # zadania etapu po kolei
},
```

- **Kolejność etapów** to kolejność w liście `CALIBRATION` albo `MAIN_TEST`.
- **Zadanie** w `items` to nazwa wariantu z `VARIANTS` (plik `builtin_tasks.py`) albo film: `{"video": "resources/media/filmy/plik.mp4", "duration": "00:04:00"}`.
- **Czas etapu** wynika z czasu jego zadań. Ekran etapu sam wylicza „czas trwania około X minut”.
- Literówka w nazwie wariantu daje błąd od razu przy starcie programu (`study.validate()`), a nie w trakcie badania.

## Własne wersje testów

### 1. Nowy wariant istniejącego zadania (bez nowego kodu)

Wariant to istniejące zadanie z innymi parametrami. Dopisujemy go do `VARIANTS` w `builtin_tasks.py`, a potem używamy jego nazwy w `study.py`:

```python
{"name": "N-back 3 z presją (3 min)", "kind": NBACK,
 "params": {"n": 3, "isi": 1500, "fixation": 1, "clock": 1, "error_sound": 1, "score": 1},
 "duration": "00:03:00"},
```

Wszystkie parametry z opisami są w słowniku `DEFAULTS`. Najważniejsze:

| Zadanie | Parametr | Co robi |
| --- | --- | --- |
| relaks | `display`, `image`, `music` | kropka, krzyżyk albo obrazek; muzyka zapętlona do końca etapu |
| N-back | `n`, `isi`, `show`, `fixation` | poziom, odstęp między literami, czas pokazania litery, krzyżyk między literami |
| N-back | `clock`, `feedback`, `error_sound`, `score` | zegar, „Błąd!”, dźwięk błędu, procent poprawnych na ekranie |
| Stroop | `mode` | `color` – nazwy kolorów (klawisze 1–4), `number` – dwie liczby (strzałki) |
| Stroop | `isi` | `color`: czas na odpowiedź |
| Stroop | `digits` | `number`: ile cyfr mają liczby – `1` = 1–9 (domyślnie), `2` = losowe liczby dwucyfrowe 10–99 |
| Stroop | `limit_start`, `limit_min`, `limit_step`, `step_every` | `number`: limit na odpowiedź, który skraca się co `step_every` prób (0 = bez limitu) |
| Stroop | `mid_message`, `tick_sound`, `trial_timer`, `score` | fałszywy ranking w połowie, tykanie, „Zostało czasu”, procent poprawnych |
| Kwadraty | `size_start`, `size_min`, `size_step` | bok kwadratu na początku, najmniejszy i o ile maleje [px] |
| Kwadraty | `visible_start`, `visible_min`, `visible_step`, `step_every` | czas na kliknięcie [ms], który skraca się co `step_every` prób |
| Kwadraty | `flee`, `flee_radius`, `flee_max` | `flee=1` – kwadrat odskakuje przed kursorem (gdy ten zbliży się na `flee_radius` px), najwyżej `flee_max` razy w próbie |
| Tekst z reklamami | `text`, `ads` | ścieżki do plików z tekstem i reklamami |
| Tekst z reklamami | `ad_min`, `ad_max`, `close_delay`, `close_delay_max` | reklama co `ad_min`–`ad_max` s; przycisk ✕ pojawia się po `close_delay`–`close_delay_max` ms (domyślnie 3–4 s) |
| Tekst z reklamami | `page_chars`, `font` | znaków na stronę (0 = według wielkości ekranu), wielkość liter |

Uwaga: w Stroopie z fałszywym rankingiem (kalibracja) `score` musi zostać `0`. Prawdziwy procent na ekranie kłóciłby się z rankingiem.

### 2. Nowy parametr istniejącego zadania

1. `builtin_tasks.py` → `DEFAULTS[...]`: dopisać parametr z wartością domyślną. Typ wartości domyślnej (int, float, tekst) decyduje o typie.
2. `builtin_task_widget.py`: użyć `self.params["nazwa"]` tam, gdzie zadanie działa.

### 3. Zupełnie nowe zadanie

Najprościej zrobić je jako **osobną klasę dziedziczącą po `BuiltinTaskWidget`**, tak jak `squares_task_widget.py` i `reading_task_widget.py`. Dostaje wtedy za darmo timery, pasek u góry, zapis do `trials.csv` i koniec etapu, a nadpisuje tylko `begin()`, `next_trial()`, `close_trial()`, obsługę klawiszy lub myszy, `score_percent()` i `summary()`. Nową klasę trzeba dopisać w `session_window.py` do słownika `task_widgets` (rodzaj zadania → okno). Tak nie zmienia się pliku z zadaniami innych osób.

Układ okna zadania: pasek (etap, próba, czas, wynik) jest przyklejony do górnej krawędzi, a reszta jest wyśrodkowana pod nim dwiema „sprężynami”. Własne elementy podklasa dodaje przez `self.insert_content(widget)`, a nie `layout.addWidget(...)`, bo wtedy trafiłyby pod dolną sprężynę.

Rozmiary czcionek i ramek są dobrane do ekranu 1920×1080. Na większym ekranie (np. 2560×1440) `main.py` powiększa cały program w tej samej proporcji (`QT_SCALE_FACTOR`), więc układ wygląda tak samo. Wyłączenie: zmienna środowiskowa `ANSIGHT_SKALA=1`.

Druga droga, czyli dopisanie zadania wprost do `builtin_task_widget.py`:

**`src/model/builtin_tasks.py`**
1. Stała z nazwą rodzaju, np. `SQUARES = "squares"`.
2. `KIND_LABELS` i `KIND_TYPE`.
3. `DEFAULTS[SQUARES]` z parametrami.
4. Wariant w `VARIANTS`.

**`src/view/measurement_page_components/builtin_task_widget.py`**
5. `begin()`: start zadania (dla zadań z próbami gałąź `else` i `next_trial()`).
6. `next_trial()`: nowy bodziec. Uwaga: ostatni `else` to PASAT, więc nowe zadanie potrzebuje własnego `elif` przed nim.
7. `keyPressEvent()` (albo zdarzenia myszy): odpowiedź przez `self.respond(...)`.
8. `close_trial()`: ocena próby (`trial["correct"]`).
9. `score_percent()` i `summary()`: wynik do podsumowania i `trials.csv`.

**`src/model/study.py`**
10. Etap z instrukcją, który używa nowego wariantu.

Wzorem mogą być kwadraty (`squares_task_widget.py`: mysz, limit czasu, przerwa po kliknięciu) albo Stroop z liczbami (`number_trial()`).

## Zapis danych – czego nie psuć

- Każde zadanie zapisuje zdarzenia przez `self.log("zdarzenie", ...)`. `log()` sam dopisuje kod osoby, etap, etykietę i `epoch_ms`.
- Zdarzenia, na których opiera się analiza: `task_start`, `task_end`, `task_abort`, `trial`, `phase`, `feedback`, `sound`.
- Nowe kolumny dopisujemy **na końcu** `TRIALS_HEADER`.
- Wszystkie ekrany mają to samo ciemne tło (`BACKGROUND`). Nowe zadanie nie powinno go zmieniać.

## Zasady pracy we dwóch

- Każdy na swojej gałęzi, przed pracą `git pull`, małe zmiany scalane często.
- Po każdej zmianie przechodzimy etap sami i sprawdzamy w `trials.csv`, czy są `task_start`, `trial` i `task_end` z sensownymi czasami.
- Nazwy etapów i wariantów bez przecinków (trafiają do CSV).
