"""Zadania wbudowane w program (bez plikow): relaks, N-back, podazanie wzrokiem, PASAT wzrokowy.

Zadanie wbudowane jest zapisywane w tabeli `tasks` jak zwykly plik, ale w kolumnie `path`
ma adres w postaci  builtin:<rodzaj>?param=wartosc&...  np.  builtin:nback?n=2&isi=2500&fast_last=60
Czas trwania etapu jest w kolumnie `end_time` (HH:MM:SS) i mozna go zmienic w Settings.

Zeby dodac nowy wariant: dopisz go do VARIANTS (pojawi sie w kreatorze etapow w Settings).
Zeby dodac nowy protokol: dopisz go do PROTOCOLS (pojawi sie pod przyciskiem "Add protocol").
"""
from urllib.parse import urlencode, parse_qsl

PREFIX = "builtin:"

REST = "rest"
NBACK = "nback"
PURSUIT = "pursuit"
PASAT = "pasat"
STROOP = "stroop"

KIND_LABELS = {
    REST: "Relaks / przerwa",
    NBACK: "N-back (litery)",
    PURSUIT: "Podążanie wzrokiem za kropką",
    PASAT: "PASAT wzrokowy (dodawanie cyfr)",
    STROOP: "Test Stroopa (kolory)",
}

# relaks i podazanie wzrokiem to etapy "relax", zadania to "stress"
KIND_TYPE = {
    REST: "relax",
    PURSUIT: "relax",
    NBACK: "stress",
    PASAT: "stress",
    STROOP: "stress",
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
    },
}

# Gotowe warianty etapow (do wyboru w kreatorze w Settings)
VARIANTS = [
    {"name": "Test Stroopa - kalibracja (2 s z presją)", "kind": STROOP,
     "params": {"isi": 2000, "show": 2000, "congruent": 0.0, "clock": 1, "error_sound": 1, "feedback": 1, "mid_message": 1, "tick_sound": 1},
     "duration": "00:03:00"},
    {"name": "Test Stroopa - spokojny (bez presji)", "kind": STROOP,
     "params": {"isi": 2500, "show": 2500, "congruent": 0.2, "clock": 0, "error_sound": 0, "feedback": 0, "mid_message": 0, "tick_sound": 0},
     "duration": "00:03:00"},
    {"name": "Relaks - dźwięki natury (3 min)", "kind": REST,
     "params": {"display": "image", "image": "resources/calibration_resources/obrazki/relax_nature.jpg", "music": "resources/calibration_resources/muzyka/rzeka.mp3"},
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
         "path": "resources/calibration_resources/filmy/relaks1.mp4", "duration": "00:01:00"},
        {"name": "Relaks film 2", "type": "relax",
         "path": "resources/calibration_resources/filmy/relaks2.mp4", "duration": "00:01:00"},
        {"name": "Relaks film 3", "type": "relax",
         "path": "resources/calibration_resources/filmy/relaks3.mp4", "duration": "00:01:00"},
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
