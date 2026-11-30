# Program do badania (srodowisko) – jak zmieniać kod

Program pokazuje osobie badanej kolejne etapy badania (relaks, N-back, PASAT, śledzenie kropki, filmy, quizy) i zapisuje, kiedy co się działo. Ten plik opisuje, **gdzie w kodzie co jest i jak dodawać własne wersje testów**.

Najważniejsza zasada: **większość zmian robi się w jednym pliku – `src/model/builtin_tasks.py`**. Nowy wariant testu albo nowy protokół to kilka linijek bez ruszania reszty programu.

## Uruchomienie

```
cd srodowisko
python main.py
```

Potrzebne biblioteki: `PyQt5`, `pywin32`, `pymediainfo`. Filmy do kalibracji (`*.mp4`) nie są w gicie – trzeba je skopiować ze wspólnego dysku do `resources/calibration_resources/`.

## Z czego składa się kod

```
srodowisko/
├── main.py                       start programu
├── src/
│   ├── controller.py             łączy okna z bazą (co się dzieje po kliknięciu przycisku)
│   ├── model/
│   │   ├── builtin_tasks.py      ZADANIA: rodzaje, parametry, warianty, protokoły
│   │   └── configuration_settings.py   zapis i odczyt bazy database.db
│   └── view/                     okna
│       ├── welcome_page.py       ekran startowy (Calibration, Test, Settings)
│       ├── settings_page.py      układanie badania
│       ├── measurement_page.py   prowadzenie badania (Test), zapis measurements.csv
│       ├── calibration_window.py stała kalibracja (film, test kolorów)
│       ├── measurement_page_components/
│       │   ├── builtin_task_widget.py   WYKONANIE zadań wbudowanych, zapis trials.csv
│       │   ├── test_widget.py           quizy z pliku .txt
│       │   └── video_widget.py          filmy
│       └── settings_page_components/
│           ├── builtin_stage_dialog.py  okno „Add built-in stage...” (formularz parametrów)
│           └── ...                      listy etapów, kolejność
└── resources/
    ├── database.db               konfiguracje i etapy (w gicie)
    ├── schema.sql                struktura bazy
    ├── calibration_resources/    dźwięki, obrazki, filmy
    ├── measurements.csv          wyniki: jeden wiersz na etap (poza gitem)
    └── trials.csv                wyniki: każda próba z dokładnym czasem (poza gitem)
```

## Jak program wykonuje badanie

1. W **Settings** dodajemy etapy. Każdy etap to wiersz w tabeli `tasks` w `database.db`. Zadanie wbudowane ma w kolumnie `path` adres w postaci `builtin:<rodzaj>?parametr=wartość`, np. `builtin:nback?n=2&isi=1500`. Czas trwania jest w kolumnie `end_time` (`HH:MM:SS`).
2. Po kliknięciu **Test** → **Start** `measurement_page.py` (funkcja `task_display`) bierze kolejne etapy i sprawdza ich `path`:
   - `builtin:...` → `BuiltinTaskWidget` (relaks, N-back, kropka, PASAT),
   - plik wideo → `VideoWidget`,
   - plik `.txt` → `TestWidget` (quiz).
3. `BuiltinTaskWidget.start()` odczytuje rodzaj i parametry funkcją `builtin_tasks.parse_path()`, pokazuje instrukcję i czeka na SPACJĘ. Potem `begin()` uruchamia zadanie, `next_trial()` pokazuje kolejne bodźce, a `finish()` kończy etap po czasie.
4. Każde zdarzenie trafia do `resources/trials.csv` (funkcja `log()`), a podsumowanie etapu do `resources/measurements.csv`.

## Własne wersje testów – od najprostszej zmiany

### 1. Nowy wariant istniejącego testu (bez nowego kodu)

Wariant to istniejący test z innymi parametrami, np. N-back 3 zamiast 2 albo szybszy PASAT. Dopisujemy go do listy `VARIANTS` w `src/model/builtin_tasks.py`:

```python
{"name": "N-back 3 z presją (zegar i komunikat przez cały czas)", "kind": NBACK,
 "params": {"n": 3, "isi": 2000, "clock": 1, "feedback": 1}, "duration": "00:04:00"},
```

- `name` – nazwa widoczna w programie (bez przecinków, bo trafia do CSV),
- `kind` – rodzaj testu: `REST`, `NBACK`, `PURSUIT`, `PASAT`,
- `params` – tylko parametry inne niż domyślne. Wszystkie parametry z opisami i wartościami domyślnymi są w słowniku `DEFAULTS` w tym samym pliku,
- `duration` – czas trwania `HH:MM:SS`.

Po zapisaniu i ponownym uruchomieniu wariant jest w **Settings → Add built-in stage...** na liście gotowych wariantów.

To samo można zrobić bez kodu: w **Add built-in stage...** wybrać „Własne ustawienia” i zmienić parametry w formularzu. Wariant w kodzie ma tę zaletę, że każdy z nas ma go po `git pull`.

### 2. Nowy protokół (całe badanie)

Protokół to lista wariantów w kolejności. Dopisujemy go do słownika `PROTOCOLS` w `builtin_tasks.py`:

```python
"Mój protokół - relaks i N-back (13 min)": [
    "Relaks - biała kropka",
    "N-back 2 z presją (2 min spokojnie, 1 min szybko, zegar, komunikat)",
    "Relaks - biała kropka",
],
```

Nazwy muszą być **dokładnie** takie jak `name` w `VARIANTS` (literówka = błąd przy dodawaniu). Czas każdego etapu bierze się z wariantu – jeśli w protokole relaks ma trwać 2 minuty, a nie 5, trzeba zrobić osobny wariant „Relaks 2 min”.

Protokół pojawia się w **Settings → Add protocol...** i dodaje wszystkie etapy naraz.

### 3. Nowy parametr istniejącego testu

Przykład: chcemy w N-back zmieniać kolor liter.

1. `builtin_tasks.py` → `DEFAULTS[NBACK]`: dopisać parametr z wartością domyślną, np. `"color": "#e6e6e6",`. Typ wartości domyślnej decyduje o typie (int, float albo tekst).
2. `builtin_stage_dialog.py` → `PARAM_UI`: dopisać opis do formularza, np. `"color": ("Kolor liter", "text"),`. Bez tego pole i tak się pojawi, tylko z surową nazwą.
3. `builtin_task_widget.py`: użyć parametru tam, gdzie test działa – tu w `next_trial()`, w stylu litery: `self.params["color"]`.

### 4. Zupełnie nowy test (np. test Stroopa)

Nowy rodzaj testu wymaga zmian w dwóch plikach. Lista miejsc, w kolejności:

**`src/model/builtin_tasks.py`**

1. Stała z nazwą rodzaju: `STROOP = "stroop"`.
2. `KIND_LABELS`: nazwa w programie, np. `STROOP: "Test Stroopa (kolory)"`.
3. `KIND_TYPE`: czy to etap `"stress"` czy `"relax"`.
4. `DEFAULTS`: wszystkie parametry z wartościami domyślnymi, np. `STROOP: {"isi": 3000, "show": 3000, "congruent": 0.3, "clock": 1, "feedback": 1}`.
5. `VARIANTS`: co najmniej jeden gotowy wariant.

**`src/view/measurement_page_components/builtin_task_widget.py`**

6. `instruction_text()`: dopisać `elif kind == builtin_tasks.STROOP:` z instrukcją dla osoby badanej. **Uwaga:** ostatni `else` w tej funkcji to instrukcja PASAT, więc nowy test musi mieć własny `elif` przed nim.
7. `begin()`: jeśli test ma coś uruchomić na starcie (zegar, dźwięki), dopisać to w gałęzi `else`, tak jak dla `NBACK`.
8. `next_trial()`: **ostatni `else` to PASAT**, więc trzeba dopisać `elif self.kind == builtin_tasks.STROOP:` przed nim. W tej gałęzi losujemy bodziec i ustawiamy `self.current = {"trial": idx + 1, "stimulus": ..., "expected": ..., "isi_ms": isi, "response": "", "rt_ms": ""}`.
9. `keyPressEvent()`: obsługa klawiszy odpowiedzi, wywołanie `self.respond(wartość)`.
10. `close_trial()`: ocena odpowiedzi – ustawienie `trial["correct"]` (np. `"1"`, `"0"`, `"no_response"`). Tu też: ostatni `else` to PASAT.
11. `summary()`: dwie krótkie wartości do `measurements.csv`, np. `["correct=%d/%d" % (...), "mean_rt_ms=%s" % ...]`.
12. Opcjonalnie `builtin_stage_dialog.py` → `PARAM_UI`: opisy nowych parametrów w formularzu.

Najprościej skopiować gałęzie N-back i pozmieniać. N-back ma już zegar (`clock`), komunikat „Błąd!” (`feedback`) i fazę presji (`fast_last`), które przydadzą się w nowych testach stresowych.

### 5. Quiz z pliku .txt i filmy (bez kodu)

- **Quiz:** plik `.txt` w UTF-8, dodawany w Settings przyciskiem **Add file**. Format w `resources/przyklad_test_matematyczny.txt` (pytanie od cyfry, 4 odpowiedzi a–d, linia `Poprawna odpowiedź: b`). Kod: `test_widget.py`.
- **Film:** plik `.mp4` dodawany przyciskiem **Add file**. Baza zapamiętuje pełną ścieżkę, więc po przeniesieniu filmu trzeba go dodać jeszcze raz. Kod: `video_widget.py`.

## Zapis danych – czego nie psuć

Każdy nowy test musi zapisywać zdarzenia przez `self.log("nazwa_zdarzenia", ...)`. Bez tego nie połączymy EKG i okularów z etapami badania.

- `log()` sam dopisuje kod osoby, numer i nazwę etapu, `epoch_ms` (czas komputera w ms od 1970 – po nim łączymy dane) i `t_ms` (czas od startu etapu).
- Zdarzenia, na których opiera się analiza: `task_start`, `task_end`, `task_abort` (zapisywane automatycznie w `begin()` i `finish()`), `trial` (każda próba, z `close_trial()`), `phase`, `sound`, `feedback`.
- Kolumny pliku są w `TRIALS_HEADER`. Nowe kolumny dopisujemy **na końcu** listy. Przy zmianie nagłówka stary `trials.csv` zostanie odłożony jako `trials_old_<data>.csv`.
- Wszystkie testy mają to samo ciemne tło (`BACKGROUND`, `FOREGROUND`), bo jasność ekranu zmienia średnicę źrenicy. Nowy test nie powinien zmieniać tła.

## Zasady pracy we dwóch

- **Pracujemy na osobnych gałęziach** (`git checkout -b nazwa`), przed pracą `git pull`.
- **`resources/database.db` zmienia się przy każdej zmianie w Settings**, a git nie umie łączyć zmian w tym pliku. Jeśli zmiany w bazie nie są potrzebne w commicie, cofamy je: `git checkout resources/database.db`. Warianty i protokoły dodajemy w kodzie (`VARIANTS`, `PROTOCOLS`), a nie ręcznie w bazie – wtedy nie ma konfliktów.
- Po każdej zmianie testu przechodzimy go sami do końca i sprawdzamy, czy w `resources/trials.csv` są wiersze `task_start`, `trial` i `task_end` z sensownymi czasami.
- Nazwy etapów bez przecinków (trafiają do CSV).
