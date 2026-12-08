"""Zadania wbudowane w program: relaks, N-back, podazanie wzrokiem, PASAT wzrokowy, Stroop (kolory i liczby),
uciekajace kwadraty, tekst z reklamami.

Zadanie ma adres w postaci  builtin:<rodzaj>?param=wartosc&...  np.  builtin:nback?n=2&isi=2500
(tylko parametry inne niz domyslne). Czas trwania jest osobno (HH:MM:SS).

Zeby dodac nowy wariant zadania: dopisz go do VARIANTS.
Kolejnosc etapow kalibracji i testu glownego jest w src/model/study.py.
"""
from urllib.parse import urlencode, parse_qsl

PREFIX = "builtin:"

REST = "rest"
NBACK = "nback"
PURSUIT = "pursuit"
PASAT = "pasat"
STROOP = "stroop"
SQUARES = "squares"   # uciekajace kwadraty (mysz) - squares_task_widget.py
READING = "reading"   # tekst z reklamami - reading_task_widget.py

KIND_LABELS = {
    REST: "Relaks / przerwa",
    NBACK: "N-back (litery)",
    PURSUIT: "Podążanie wzrokiem za kropką",
    PASAT: "PASAT wzrokowy (dodawanie cyfr)",
    STROOP: "Test Stroopa (kolory)",
    SQUARES: "Uciekające kwadraty (myszka)",
    READING: "Tekst z reklamami",
}

# relaks i podazanie wzrokiem to etapy "relax", zadania to "stress"
KIND_TYPE = {
    REST: "relax",
    PURSUIT: "relax",
    NBACK: "stress",
    PASAT: "stress",
    STROOP: "stress",
    SQUARES: "stress",
    READING: "stress",
}

# Wszystkie parametry kazdego rodzaju z wartosciami domyslnymi (czasy w ms, chyba ze napisano inaczej)
DEFAULTS = {
    REST: {
        "display": "dot",        # dot = biala kropka, cross = krzyzyk, image = obrazek z `image`
        "image": "",             # sciezka do obrazka (dla display=image)
        "music": "",             # sciezka do muzyki (mp3/wav), puste = cisza; zapetlana do konca etapu
        "startle": 0,            # 1 = jeden niespodziewany dzwiek w losowej chwili
        "startle_from": 0.5,     # ... miedzy tym ulamkiem czasu etapu
        "startle_to": 0.83,      # ... a tym
    },
    NBACK: {
        "n": 2,                  # 0 = reaguj na litere `target`, 1 = jak poprzednia, 2 = jak sprzed dwoch...
        "isi": 2500,             # odstep miedzy literami
        "show": 500,             # jak dlugo litera jest widoczna
        "targets": 0.3,          # odsetek prob, w ktorych trzeba nacisnac spacje
        "target": "X",           # litera-cel dla 0-back
        "fast_last": 0,          # ostatnie ile SEKUND etapu to faza presji (0 = brak)
        "isi_fast": 1500,        # odstep miedzy literami w fazie presji
        "clock": 0,              # 1 = zegar odliczajacy w fazie presji (cale zadanie, gdy fast_last=0)
        "feedback": 0,           # 1 = komunikat "Blad!" po pomylce w fazie presji (j.w.)
        "sounds": 0,             # liczba dzwiekow rozpraszajacych w losowych chwilach
        "fixation": 0,           # 1 = krzyzyk "+" na ekranie miedzy literami
        "error_sound": 0,        # 1 = dzwiek przy pomylce w fazie presji
        "score": 0,              # 1 = procent poprawnych widoczny na ekranie (na czerwono)
    },
    PURSUIT: {
        "pattern": "horizontal", # horizontal = lewo-prawo, circle = po okregu
        "period": 6000,          # czas jednego pelnego cyklu ruchu kropki
        "amplitude": 0.3,        # zasieg ruchu jako ulamek szerokosci/wysokosci ekranu
        "dot": 24,               # srednica kropki w pikselach
        "log_hz": 10,            # ile razy na sekunde zapisywac pozycje kropki do trials.csv
    },
    PASAT: {
        "isi1": 3000,            # odstep miedzy cyframi w 1. polowie etapu
        "isi2": 2000,            # ... w 2. polowie
        "show": 800,             # jak dlugo cyfra jest widoczna
    },
    STROOP: {
        "isi": 2000,             # czas na odpowiedz i odstep miedzy bodzcami [ms]
        "show": 2000,            # jak dlugo slowo jest widoczne [ms]
        "congruent": 0.0,        # odsetek prob zgodnych (0 = zawsze inny kolor niz slowo)
        "clock": 1,              # 1 = zegar odliczajacy czas w tle
        "error_sound": 1,              # 1 = dzwiek przy bledzie lub braku odpowiedzi
        "feedback": 1,           # 1 = komunikat "Blad!" po pomylce
        "mid_message": 1,        # 1 = komunikat w polowie etapu, ze idzie slabo
        "tick_sound": 1,         # 1 = dzwiek tykania w trakcie testu
        "mode": "color",         # color = nazwy kolorow (klawisze 1-4), number = dwie liczby (strzalki)
        "limit_start": 0,        # [number] limit na odpowiedz na poczatku [ms], 0 = bez limitu
        "limit_min": 700,        # [number] najkrotszy limit [ms]
        "limit_step": 100,       # [number] o ile skraca sie limit [ms] ...
        "step_every": 10,        # [number] ... co tyle prob
        "gap": 400,              # [number] przerwa po odpowiedzi przed kolejna para liczb [ms]
        "digits": 1,             # [number] ile cyfr maja liczby: 1 = 1-9, 2 = losowe 10-99
        "score": 0,              # 1 = procent poprawnych widoczny na ekranie (na czerwono)
        "trial_timer": 1,        # 1 = odliczanie "Zostalo czasu" przy kazdej probie (gdy jest limit)
    },
    SQUARES: {
        "size_start": 140,       # bok kwadratu na poczatku [px] ...
        "size_min": 40,          # ... najmniejszy [px]
        "size_step": 10,         # ... o ile maleje [px] co `step_every` prob
        "visible_start": 1200,   # jak dlugo kwadrat jest widoczny na poczatku [ms] (czas na klikniecie) ...
        "visible_min": 600,      # ... najkrocej [ms]
        "visible_step": 100,     # ... o ile krocej [ms] co `step_every` prob
        "step_every": 10,        # co ile prob kwadrat jest mniejszy i szybszy
        "gap": 300,              # przerwa miedzy kwadratami [ms]
        "flee": 0,               # 1 = kwadrat UCIEKA przed kursorem (odskakuje, gdy kursor sie zbliza)
        "flee_radius": 150,      # [flee] odleglosc kursora od srodka kwadratu, przy ktorej odskakuje [px]
        "flee_max": 2,           # [flee] ile razy najwyzej odskoczy w jednej probie (potem da sie trafic)
        "error_sound": 1,        # 1 = dzwiek przy pudle lub braku klikniecia
        "feedback": 1,           # 1 = komunikat "Pudło!" / "Za wolno!"
        "score": 1,              # 1 = procent trafien widoczny na ekranie (na czerwono)
        "trial_timer": 1,        # 1 = odliczanie "Zostalo czasu" przy kazdym kwadracie
    },
    READING: {
        "text": "resources/teksty/tekst.txt",       # tekst do czytania (akapity oddzielone pusta linia)
        "ads": "resources/teksty/reklamy.txt",      # reklamy: oddzielone pusta linia, 1. linia = naglowek
        "page_chars": 0,         # 0 = strony dopasowane do ekranu (mierzone); >0 = najwyzej tyle znakow na stronie
        "font": 30,              # wielkosc liter tekstu [px]
        "ad_min": 40,            # pierwsza i kolejne reklamy pojawiaja sie co ad_min ... [s]
        "ad_max": 70,            # ... do ad_max sekund (losowo)
        "close_delay": 3000,     # przycisk X do zamkniecia reklamy pojawia sie po close_delay ...
        "close_delay_max": 4000, # ... do close_delay_max ms (losowo)
    },
}

# Gotowe warianty etapow (do wyboru w kreatorze w Settings)
VARIANTS = [
    {"name": "Test Stroopa - kalibracja (2 s z presją)", "kind": STROOP,
     "params": {"isi": 2000, "show": 2000, "congruent": 0.0, "clock": 1, "error_sound": 1, "feedback": 1, "mid_message": 1, "tick_sound": 1},
     "duration": "00:03:00"},
    {"name": "Test Stroopa - spokojny (bez presji)", "kind": STROOP,
     "params": {"isi": 2500, "show": 2500, "congruent": 0.2, "clock": 0, "error_sound": 0, "feedback": 0, "mid_message": 0, "tick_sound": 0,
                "trial_timer": 0},
     "duration": "00:03:00"},
    # ---- test glowny (przebieg w src/model/study.py) ----
    {"name": "Relaks - muzyka i obrazek (3 min)", "kind": REST,
     "params": {"display": "image", "image": "resources/media/obrazki/relax_nature2.jpg",
                "music": "resources/media/muzyka/pianino.mp3"},
     "duration": "00:03:00"},
    {"name": "Relaks - dźwięki natury (4 min)", "kind": REST,
     "params": {"display": "image", "image": "resources/media/obrazki/relax_nature.jpg",
                "music": "resources/media/muzyka/deszcz.mp3"},
     "duration": "00:04:00"},
    {"name": "N-back 2 łatwy (2 min, litera 0.5 s, krzyżyk 2 s)", "kind": NBACK,
     "params": {"n": 2, "isi": 2500, "show": 500, "fixation": 1}, "duration": "00:02:00"},
    {"name": "N-back 2 szybki z zegarem (3 min)", "kind": NBACK,
     "params": {"n": 2, "isi": 1500, "show": 500, "fixation": 1, "clock": 1, "feedback": 1, "error_sound": 1,
                "score": 1},
     "duration": "00:03:00"},
    {"name": "Liczby - bez limitu czasu (1 min)", "kind": STROOP,
     "params": {"mode": "number", "digits": 2, "limit_start": 0, "congruent": 0.5, "clock": 0, "error_sound": 0, "feedback": 0,
                "mid_message": 0, "tick_sound": 0, "score": 1},
     "duration": "00:01:00"},
    {"name": "Liczby - malejący limit czasu (3 min)", "kind": STROOP,
     "params": {"mode": "number", "digits": 2, "limit_start": 1500, "limit_min": 700, "limit_step": 100, "step_every": 10,
                "congruent": 0.3, "clock": 1, "error_sound": 1, "feedback": 1, "mid_message": 0, "tick_sound": 0,
                "score": 1},
     "duration": "00:03:00"},
    {"name": "Uciekające kwadraty (3 min)", "kind": SQUARES, "params": {}, "duration": "00:03:00"},
    {"name": "Tekst z reklamami (10 min)", "kind": READING, "params": {}, "duration": "00:10:00"},
    {"name": "Relaks - dźwięki natury (3 min)", "kind": REST,
     "params": {"display": "image", "image": "resources/media/obrazki/relax_nature.jpg", "music": "resources/media/muzyka/rzeka.mp3"},
     "duration": "00:03:00"},
    {"name": "Relaks - biała kropka", "kind": REST, "params": {"display": "dot"}, "duration": "00:05:00"},
    {"name": "Relaks - krzyżyk", "kind": REST, "params": {"display": "cross"}, "duration": "00:05:00"},
    {"name": "Przerwa z niespodziewanym dźwiękiem", "kind": REST,
     "params": {"display": "dot", "startle": 1}, "duration": "00:03:00"},
    {"name": "N-back 2 z presją (2 min spokojnie, 1 min szybko, zegar, komunikat)", "kind": NBACK,
     "params": {"n": 2, "isi": 2500, "fast_last": 60, "isi_fast": 1500, "clock": 1, "feedback": 1},
     "duration": "00:03:00"},
    {"name": "N-back 1 spokojny", "kind": NBACK, "params": {"n": 1, "isi": 2500}, "duration": "00:03:00"},
    {"name": "N-back 2 szybki z dźwiękami", "kind": NBACK,
     "params": {"n": 2, "isi": 1500, "sounds": 4}, "duration": "00:03:00"},
    {"name": "0-back (litera X) - zadanie kontrolne", "kind": NBACK,
     "params": {"n": 0, "isi": 2500}, "duration": "00:03:00"},
    {"name": "Podążanie wzrokiem - lewo/prawo", "kind": PURSUIT,
     "params": {"pattern": "horizontal"}, "duration": "00:03:00"},
    {"name": "Podążanie wzrokiem - po okręgu", "kind": PURSUIT,
     "params": {"pattern": "circle"}, "duration": "00:03:00"},
    {"name": "PASAT 2 poziomy (3 s, potem 2 s)", "kind": PASAT, "params": {}, "duration": "00:03:00"},
    {"name": "PASAT 2 poziomy trudniejszy (2,4 s, potem 1,6 s)", "kind": PASAT,
     "params": {"isi1": 2400, "isi2": 1600}, "duration": "00:03:00"},
]


def variant(name):
    return next(v for v in VARIANTS if v["name"] == name)


# Gotowe protokoly (cale badanie) - lista nazw wariantow w kolejnosci
PROTOCOLS = {
    "Kalibracja - film, Stroop, relaks (ok. 9 min)": [
        {"name": "Relaks film 1", "type": "relax",
         "path": "resources/media/filmy/relaks1.mp4", "duration": "00:01:00"},
        {"name": "Relaks film 2", "type": "relax",
         "path": "resources/media/filmy/relaks2.mp4", "duration": "00:01:00"},
        {"name": "Relaks film 3", "type": "relax",
         "path": "resources/media/filmy/relaks3.mp4", "duration": "00:01:00"},
        "Test Stroopa - kalibracja (2 s z presją)",
        "Relaks - dźwięki natury (3 min)",
    ],
    "Listopad - 4 etapy (ok. 14 min)": [
        "Relaks - biała kropka",
        "N-back 2 z presją (2 min spokojnie, 1 min szybko, zegar, komunikat)",
        "Podążanie wzrokiem - lewo/prawo",
        "PASAT 2 poziomy (3 s, potem 2 s)",
    ],
    "Rozszerzony - 7 etapów (ok. 28 min)": [
        "Relaks - krzyżyk",
        "N-back 1 spokojny",
        "N-back 2 szybki z dźwiękami",
        "Przerwa z niespodziewanym dźwiękiem",
        "0-back (litera X) - zadanie kontrolne",
        "PASAT 2 poziomy (3 s, potem 2 s)",
        "Relaks - krzyżyk",
    ],
}


def make_path(kind, params=None):
    # zapisujemy tylko parametry inne niz domyslne, zeby adres byl krotki
    changed = {k: v for k, v in (params or {}).items() if DEFAULTS[kind].get(k) != v}
    query = urlencode(changed)
    return PREFIX + kind + ("?" + query if query else "")


def is_builtin(path):
    return isinstance(path, str) and path.startswith(PREFIX)


def parse_path(path):
    """'builtin:nback?n=2' -> ('nback', {pelne parametry z wartosciami domyslnymi})."""
    body = path[len(PREFIX):]
    kind, _, query = body.partition("?")
    if kind not in DEFAULTS:
        raise ValueError("unknown built-in task: " + kind)
    params = dict(DEFAULTS[kind])
    for key, value in parse_qsl(query):
        default = DEFAULTS[kind].get(key)
        if isinstance(default, float):
            params[key] = float(value)
        elif isinstance(default, int):
            params[key] = int(float(value))
        else:
            params[key] = value
    return kind, params


def task_row(name, kind, params, duration, number=None):
    """Wiersz do tabeli tasks: [name, type, path, begin_time, end_time]. Nazwa bez przecinkow (CSV)."""
    label = name.replace(",", "")
    if number is not None:
        label = "%d %s" % (number, label)
    return [label, KIND_TYPE[kind], make_path(kind, params), "00:00:00", duration]


def protocol_tasks(protocol_name):
    rows = []
    for number, item in enumerate(PROTOCOLS[protocol_name], start=1):
        if isinstance(item, dict):
            label = "%d %s" % (number, item["name"].replace(",", ""))
            rows.append([label, item["type"], item["path"], "00:00:00", item["duration"]])
        else:
            v = variant(item)
            rows.append(task_row(v["name"], v["kind"], v["params"], v["duration"], number))
    return rows


def duration_ms(text, default_ms):
    try:
        h, m, s = (int(x) for x in text.split(":"))
    except (AttributeError, ValueError):
        return default_ms
    return ((h * 60 + m) * 60 + s) * 1000 or default_ms
