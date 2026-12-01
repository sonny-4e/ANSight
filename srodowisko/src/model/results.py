"""Zapis wynikow: kazda osoba/sesja ma wlasny folder w resources/wyniki.

resources/wyniki/P01_2026-12-02_1015/
    ankieta.csv   dane osoby (kod, plec, wiek, reka)
    trials.csv    kazde zdarzenie i proba z dokladnym czasem (kalibracja i test)
    etapy.csv     jeden wiersz na etap: poczatek, koniec, etykieta, wynik
"""
import csv
import os
import re
from datetime import datetime

RESULTS_DIR = "resources/wyniki"

STAGES_HEADER = ["part", "stage", "stage_name", "label", "start_epoch_ms", "end_epoch_ms",
                 "start_time", "end_time", "score_pct", "threshold_pct", "aborted", "note"]


def clean_code(code):
    """Kod osoby do nazwy folderu: tylko litery, cyfry, '-' i '_'."""
    return re.sub(r"[^A-Za-z0-9_-]", "", code.strip())


def create_session_folder(code, survey):
    folder = os.path.join(RESULTS_DIR, "%s_%s" % (code, datetime.now().strftime("%Y-%m-%d_%H%M")))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "ankieta.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["code", "sex", "age", "hand", "created"])
        writer.writerow([code, survey.get("sex", ""), survey.get("age", ""), survey.get("hand", ""),
                         datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    return folder


def append_stage(folder, row):
    path = os.path.join(folder, "etapy.csv")
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=STAGES_HEADER, extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerow(row)


def time_text(epoch_ms):
    return datetime.fromtimestamp(epoch_ms / 1000).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
