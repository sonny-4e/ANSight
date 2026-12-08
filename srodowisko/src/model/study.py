"""Przebieg badania zapisany w kodzie: kalibracja i test glowny.

Zeby zmienic badanie, zmieniamy listy CALIBRATION i MAIN_TEST ponizej - w programie nie ma juz
ekranu do ukladania etapow.

Kazdy etap to slownik:
  title      - nazwa etapu na ekranie, np. "Litery - wersja szybka"
  label      - etykieta do danych uczacych: "relax", "load" (wysilek bez presji) albo "stress"
  points     - instrukcja dla badanego, kazdy punkt osobno (numerowana lista jak w StressInduction);
               jeden punkt = jedna linia na ekranie, wiec do ok. 85 znakow
  items      - zadania etapu wykonywane jedno po drugim:
                 nazwa wariantu z builtin_tasks.VARIANTS
                 albo film: {"video": "resources/...mp4", "duration": "HH:MM:SS"}
  threshold  - (opcjonalnie) "minimalny wynik" w % - pokazywany przed zadaniem i w podsumowaniu

Brakujacy film jest zastepowany kropka na ekranie przez ten sam czas (do testowania bez plikow).
Film krotszy niz `duration` jest zapetlany, dluzszy - ucinany.

Media (filmy, muzyka, obrazki, dzwieki) sa w resources/media/ - kopia folderu "Media" ze wspolnego
Dysku Google (podfoldery filmy, muzyka, obrazki, dzwieki). Nie sa w gicie.
Pliki z Dysku uzyte w badaniu: filmy relaks11 i relaks10 (kalibracja, wg Julki: film -> Stroop -> film),
relaks4-7 i relaks1-3 (test), relaks8-9 nieuzywane; obrazki relax_nature.jpg, relax_nature2.jpg;
muzyka pianino.mp3 i deszcz.mp3 (test); dzwieki Blad.wav i Zegar.wav.
"""
from src.model import builtin_tasks

CALIBRATION_NAME = "kalibracja"
MAIN_TEST_NAME = "test"

RELAX_POINTS = [
    "Usiądź wygodnie i patrz na ekran.",
    "Zrelaksuj się, ale NIE zamykaj oczu.",
    "Nie mów i nie zmieniaj pozycji.",
]

CALIBRATION = [
    {
        "title": "Relaks – spokojne nagrania",
        "label": "relax",
        "points": RELAX_POINTS,
        # film relaks11 trwa 2:51 - etap tyle samo, zeby film nie zaczynal sie od nowa pod koniec
        "items": [{"video": "resources/media/filmy/relaks11.mp4", "duration": "00:02:51"}],
    },
    {
        "title": "Zadanie KOLORY",
        "label": "stress",
        "points": [
            "Na ekranie pojawią się nazwy kolorów napisane różnymi kolorami.",
            "Wybierz, JAKI KOLOR WIDZISZ NA EKRANIE (kolor liter, nie znaczenie słowa).",
            "Klawisze: 1 – CZERWONY,  2 – ZIELONY,  3 – NIEBIESKI,  4 – ŻÓŁTY.",
            "Na odpowiedź masz 2 sekundy. Błąd sygnalizuje dźwięk.",
            "Twoje wyniki są na bieżąco porównywane z resztą badanych.",
            "W połowie zobaczysz swój ranking na tle pozostałych uczestników.",
            "Wykonuj zadanie w ciszy.",
        ],
        "threshold": 90,
        "items": ["Test Stroopa - kalibracja (2 s z presją)"],
    },
    {
        "title": "Relaks – spokojne nagrania",
        "label": "relax",
        "points": RELAX_POINTS,
        # film relaks10 trwa 2:55
        "items": [{"video": "resources/media/filmy/relaks10.mp4", "duration": "00:02:55"}],
    },
]

MAIN_TEST = [
    {
        "title": "Relaks – muzyka",
        "label": "relax",
        "points": RELAX_POINTS[:1] + ["Wsłuchaj się w płynącą muzykę."] + RELAX_POINTS[1:],
        "items": ["Relaks - muzyka i obrazek (3 min)"],
    },
    {
        "title": "Litery – wersja łatwa",
        "label": "load",
        "points": [
            "Na środku ekranu będą pojawiać się litery, a między nimi krzyżyk.",
            "Naciśnij SPACJĘ, gdy litera jest taka sama jak litera sprzed DWÓCH liter.",
            "Przykład: B – K – B  →  przy drugim B naciśnij SPACJĘ.",
            "W pozostałych przypadkach nic nie naciskaj.",
            "Nie ma presji czasu – pracuj spokojnie.",
        ],
        "items": ["N-back 2 łatwy (2 min, litera 0.5 s, krzyżyk 2 s)"],
    },
    {
        "title": "Litery – wersja szybka",
        "label": "stress",
        "points": [
            "Litery będą pojawiać się szybciej.",
            "Naciśnij SPACJĘ, gdy litera jest taka sama jak litera sprzed DWÓCH liter.",
            "Błędna odpowiedź będzie sygnalizowana sygnałem dźwiękowym.",
            "Pominięcie właściwej litery jest traktowane jako błąd.",
        ],
        "threshold": 90,
        "items": ["N-back 2 szybki z zegarem (3 min)"],
    },
    {
        "title": "Relaks – spokojne nagrania",
        "label": "relax",
        "points": RELAX_POINTS,
        "items": [
            {"video": "resources/media/filmy/relaks4.mp4", "duration": "00:01:00"},
            {"video": "resources/media/filmy/relaks5.mp4", "duration": "00:01:00"},
            {"video": "resources/media/filmy/relaks6.mp4", "duration": "00:01:00"},
            {"video": "resources/media/filmy/relaks7.mp4", "duration": "00:01:00"},
        ],
    },
    {
        "title": "Liczby – część 1",
        "label": "load",
        "points": [
            "Na środku ekranu zobaczysz dwie liczby różnej wielkości.",
            "Wskaż liczbę o WIĘKSZEJ WARTOŚCI (nie większą na ekranie).",
            "Klawisze: STRZAŁKA W LEWO – lewa liczba,  STRZAŁKA W PRAWO – prawa liczba.",
            "W tej części nie ma limitu czasu.",
        ],
        "items": ["Liczby - bez limitu czasu (1 min)"],
    },
    {
        "title": "Liczby – część 2",
        "label": "stress",
        "points": [
            "To samo zadanie: wskaż liczbę o WIĘKSZEJ WARTOŚCI strzałką.",
            "Czas na odpowiedź będzie się stopniowo skracał.",
            "Błędna odpowiedź będzie sygnalizowana sygnałem dźwiękowym.",
            "Brak odpowiedzi w wyznaczonym czasie liczy się jako błąd.",
        ],
        "threshold": 90,
        "items": ["Liczby - malejący limit czasu (3 min)"],
    },
    {
        "title": "Relaks – dźwięki natury",
        "label": "relax",
        "points": RELAX_POINTS,
        "items": ["Relaks - dźwięki natury (4 min)"],
    },
    {
        "title": "Kwadraty",
        "label": "stress",
        "points": [
            "Na ekranie będą pojawiać się kwadraty w różnych miejscach.",
            "Kliknij myszką każdy kwadrat, zanim zniknie.",
            "Kwadraty będą coraz mniejsze i będą znikać coraz szybciej.",
            "Pudło albo brak kliknięcia będzie sygnalizowane dźwiękiem.",
        ],
        "threshold": 90,
        "items": ["Uciekające kwadraty (3 min)"],
    },
    {
        "title": "Relaks – spokojne nagrania",
        "label": "relax",
        "points": RELAX_POINTS,
        "items": [
            # relaks10 jest teraz w kalibracji - tu filmy, ktorych kalibracja juz nie uzywa (kazdy >= 75 s)
            {"video": "resources/media/filmy/relaks1.mp4", "duration": "00:01:00"},
            {"video": "resources/media/filmy/relaks2.mp4", "duration": "00:01:00"},
            {"video": "resources/media/filmy/relaks3.mp4", "duration": "00:01:00"},
        ],
    },
    {
        "title": "Czytanie tekstu",
        "label": "stress",
        "points": [
            "Przeczytaj uważnie opowiadanie – strona po stronie.",
            "Następna strona: STRZAŁKA W PRAWO, poprzednia: STRZAŁKA W LEWO.",
            "Czytanie będą przerywać reklamy. Zamknij reklamę, klikając ✕ w jej rogu.",
            "Czytaj w swoim tempie i w ciszy.",
        ],
        "items": ["Tekst z reklamami (10 min)"],
    },
]

STUDIES = {CALIBRATION_NAME: CALIBRATION, MAIN_TEST_NAME: MAIN_TEST}

DEBRIEF_TEXT = (
    "KONIEC BADANIA – WAŻNA INFORMACJA\n\n"
    "Dziękujemy za udział.\n\n"
    "Wszystkie dane odnośnie Twoich wyników, miejsca w rankingu oraz komunikaty o słabej reakcji były FAŁSZYWE.\n"
    "Była to część badania, która miała wywołać u Ciebie krótkotrwałą presję i stres.\n"
    "Twoje rzeczywiste wyniki nie odbiegały od normy."
)

CALIBRATION_END_TEXT = "Koniec kalibracji.\n\nDziękujemy. Poczekaj na prowadzącego."


def item_task(item, number):
    """Etap -> wiersz zadania [id, nazwa, typ, sciezka, poczatek, czas_trwania] dla widgetow zadan."""
    if isinstance(item, dict):
        name = item["video"].replace("\\", "/").split("/")[-1]
        return [number, name, "relax", item["video"], "00:00:00", item["duration"]]
    v = builtin_tasks.variant(item)
    return [number] + builtin_tasks.task_row(v["name"], v["kind"], v["params"], v["duration"])


def stage_duration_ms(stage):
    total = 0
    for number, item in enumerate(stage["items"]):
        total += builtin_tasks.duration_ms(item_task(item, number)[5], 0)
    return total


def duration_text(ms):
    """180000 -> 'czas trwania około 3 minut' (polska odmiana jak w StressInduction)."""
    minutes = max(1, round(ms / 60000))
    if minutes == 1:
        word = "minuty"
    elif minutes % 10 in (2, 3, 4) and minutes % 100 not in (12, 13, 14):
        word = "minuty"
    else:
        word = "minut"
    return "czas trwania około %d %s" % (minutes, word)


def validate():
    """Sprawdza, czy wszystkie warianty z przebiegu istnieja (literowka = blad przy starcie)."""
    for study in STUDIES.values():
        for stage in study:
            for number, item in enumerate(stage["items"]):
                item_task(item, number)
