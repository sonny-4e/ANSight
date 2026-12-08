"""Okno pelnoekranowe uruchamiajace zadania wbudowane: relaks, N-back, podazanie wzrokiem, PASAT wzrokowy, Stroop.

Wszystkie etapy maja to samo tlo i bodzce na srodku ekranu - wazne dla pomiaru zrenicy
w Tobii Pro Glasses 3 (zrenica reaguje tez na jasnosc ekranu).

Kazda proba, dzwiek, zmiana fazy i pozycja kropki trafiaja do resources/trials.csv z dokladnym czasem
(epoch_ms = milisekundy od 1970-01-01 UTC, system_time = czas lokalny komputera),
zeby dalo sie je dopasowac do nagrania z okularow i EKG.
"""
import csv
import math
import os
import random
import time
from datetime import datetime

from PyQt5 import QtCore, QtMultimedia
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QPixmap
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QLayout

from src.model import builtin_tasks

TRIALS_CSV = "resources/trials.csv"
TRIALS_HEADER = ["user", "task_no", "task_name", "kind", "event", "epoch_ms", "system_time", "t_ms",
                 "trial", "stimulus", "expected", "response", "correct", "rt_ms", "isi_ms", "x_px", "y_px",
                 "part", "stage", "stage_name", "label"]
# pola przekazywane przez okno sesji (context) i dopisywane do kazdego wiersza trials.csv
CONTEXT_FIELDS = ["part", "stage", "stage_name", "label"]

SOUND_DISTRACTOR = "resources/calibration_resources/alarm_2.wav"
SOUND_STARTLE = "resources/calibration_resources/alarm2sec.wav"
SOUND_ERROR = "resources/media/dzwieki/Blad.wav"
SOUND_TICK = "resources/media/dzwieki/Zegar.wav"

# litery dla N-back (bez X - X jest celem w 0-back)
LETTERS = "BCDFGHJKLMNPRSTVZ"

# (nazwa_koloru, kolor_czcionki_hex, klawisz_Qt, kod_odpowiedzi)
STROOP_COLORS = [
    ("CZERWONY", "#ff5252", QtCore.Qt.Key_1, "1_CZERWONY"),
    ("ZIELONY", "#5cd65c", QtCore.Qt.Key_2, "2_ZIELONY"),
    ("NIEBIESKI", "#4da6ff", QtCore.Qt.Key_3, "3_NIEBIESKI"),
    ("ŻÓŁTY", "#ffd54f", QtCore.Qt.Key_4, "4_ZOLTY"),
]
STROOP_KEY_MAP = {
    QtCore.Qt.Key_1: "1_CZERWONY",
    QtCore.Qt.Key_2: "2_ZIELONY",
    QtCore.Qt.Key_3: "3_NIEBIESKI",
    QtCore.Qt.Key_4: "4_ZOLTY",
}

# Stroop z liczbami: odpowiedz strzalka po stronie liczby o wiekszej wartosci
NUMBER_KEY_MAP = {
    QtCore.Qt.Key_Left: "left",
    QtCore.Qt.Key_Right: "right",
}
NUMBER_FONT_BIG = 170
NUMBER_FONT_SMALL = 80

HUD_RED = "#ff5252"

RANKING_PAUSE_MS = 10000

RANKING_TEXT = (
    "AKTUALNY RANKING UCZESTNIKÓW – POŁOWA ZADANIA\n"
    "TWOJA OBECNA POZYCJA: 10/12 miejsce\n\n"
    "ŚREDNI CZAS REAKCJI GRUPY: 0.88 s  /  TWÓJ WYNIK: 1.27 s\n"
    "POPRAWNOŚĆ GRUPY: 91%  /  TWÓJ WYNIK: 74%\n\n"
    "WYNIK JEST PONIŻEJ ŚREDNIEJ\n"
    "REAGUJ SZYBCIEJ NA ZADANIA I SPRÓBUJ POPEŁNIAĆ MNIEJ BŁĘDÓW W DRUGIEJ CZĘŚCI ZADANIA"
)

BACKGROUND = "#323232"
FOREGROUND = "#e6e6e6"

DIGIT_KEYS = {getattr(QtCore.Qt, "Key_%d" % d): str(d) for d in range(10)}

_checked_files = set()


def instruction_text(kind, params):
    if kind == builtin_tasks.REST:
        look_at = {"dot": "kropkę", "cross": "krzyżyk", "image": "obrazek"}.get(params["display"], "kropkę")
        body = "Odpoczynek\n\nPatrz spokojnie na %s na środku ekranu.\nNie musisz nic robić." % look_at
    elif kind == builtin_tasks.PURSUIT:
        body = "Śledzenie kropki\n\nNa ekranie pojawi się poruszająca się kropka.\n" \
               "Śledź ją wzrokiem przez cały czas.\nNie ruszaj głową, poruszaj tylko oczami."
    elif kind == builtin_tasks.NBACK:
        n = params["n"]
        if n == 0:
            rule = "Naciśnij SPACJĘ, gdy zobaczysz literę %s." % params["target"]
        elif n == 1:
            rule = "Naciśnij SPACJĘ, gdy litera jest taka sama\njak litera bezpośrednio przed nią."
        else:
            rule = "Naciśnij SPACJĘ, gdy litera jest taka sama\njak litera sprzed %d liter." % n
        body = "Zadanie z literami\n\nNa środku ekranu będą pojawiać się litery.\n" + rule + \
               "\nW pozostałych przypadkach nic nie naciskaj."
    elif kind == builtin_tasks.STROOP:
        body = "Zadanie KOLORY\n\n" \
               "Na ekranie pojawią się kolory oraz nazwy kolorów.\n" \
               "Twoim zadaniem jest wybranie, JAKI KOLOR WIDZISZ NA EKRANIE,\n" \
               "w jak najszybszym czasie.\n\n" \
               "Wykonuj zadanie w ciszy.\n" \
               "Na odpowiedź masz 2 sekundy.\n" \
               "Twoje wyniki będą na bieżąco porównywane z resztą badanych.\n" \
               "W połowie zobaczysz swój ranking porównany z pozostałymi uczestnikami badania.\n\n" \
               "1 – CZERWONY      2 – ZIELONY      3 – NIEBIESKI      4 – ŻÓŁTY"
    else:
        body = "Zadanie z cyframi\n\nNa ekranie będą pojawiać się cyfry.\n" \
               "Dodaj każdą nową cyfrę do cyfry poprzedniej\ni wpisz wynik na klawiaturze.\n" \
               "Dodawaj zawsze dwie ostatnie cyfry,\nnie swój poprzedni wynik.\n\n" \
               "Przykład: cyfry 3 i 5 – wpisz 8;  potem cyfra 2 – wpisz 7 (5 + 2)."
    return body + "\n\n\nNaciśnij SPACJĘ, aby rozpocząć."


class BuiltinTaskWidget(QWidget):
    task_ended = QtCore.pyqtSignal(list)

    def __init__(self):
        super(BuiltinTaskWidget, self).__init__()
        self.setWindowTitle("Task")
        self.setStyleSheet("background-color: %s; color: %s;" % (BACKGROUND, FOREGROUND))
        self.setCursor(QtCore.Qt.BlankCursor)

        # UKLAD: pasek (hud) przyklejony do gornej krawedzi, reszta (zegar, bodziec, legenda) na srodku
        # ponizej - rozpychana dwoma "sprezynami" (stretch) dodanymi na koncu __init__
        layout = QVBoxLayout()
        self.setLayout(layout)
        # okno zadania ma zawsze rozmiar ekranu - elementy nie moga wymuszac okna wiekszego niz ekran
        layout.setSizeConstraint(QLayout.SetNoConstraint)

        # pasek u gory jak w StressInduction: etap i numer proby | "Zostalo czasu" | procent poprawnych
        self.hud = QWidget()
        hud_layout = QHBoxLayout()
        hud_layout.setContentsMargins(40, 20, 40, 0)
        self.hud.setLayout(hud_layout)
        self.hud_left = QLabel("")
        self.hud_left.setStyleSheet("font-family: Arial; font-size: 26px; color: #c8c8c8;")
        self.hud_timer = QLabel("")
        self.hud_timer.setAlignment(QtCore.Qt.AlignCenter)
        self.hud_timer.setStyleSheet("font-family: Arial; font-size: 30px; font-weight: bold; color: %s;" % HUD_RED)
        self.hud_score = QLabel("")
        self.hud_score.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.hud_score.setStyleSheet("font-family: Arial; font-size: 30px; font-weight: bold; color: %s;" % HUD_RED)
        hud_layout.addWidget(self.hud_left, 1)
        hud_layout.addWidget(self.hud_timer, 1)
        hud_layout.addWidget(self.hud_score, 1)
        self.hud.hide()
        layout.addWidget(self.hud)

        # zegar odliczajacy (faza presji w N-back / Stroop) - u gory ekranu
        self.clock_label = QLabel("")
        self.clock_label.setAlignment(QtCore.Qt.AlignCenter)
        self.clock_label.setStyleSheet("font-size: 44px; color: #c8c8c8;")
        layout.addWidget(self.clock_label)

        # przypomnienie o pozycji w rankingu w 2. polowie Stroopa
        self.warning_label = QLabel("")
        self.warning_label.setAlignment(QtCore.Qt.AlignCenter)
        self.warning_label.setStyleSheet("font-size: 24px; color: #ff8a65; font-weight: bold;")
        self.warning_label.hide()
        layout.addWidget(self.warning_label)

        # pelny ekran rankingu wyswietlany w polowie zadania Stroopa
        self.ranking_label = QLabel("")
        self.ranking_label.setAlignment(QtCore.Qt.AlignCenter)
        self.ranking_label.setStyleSheet("font-size: 28px; color: #ff8a65; font-weight: bold; line-height: 1.4;")
        self.ranking_label.hide()
        layout.addWidget(self.ranking_label)

        self.instruction_label = QLabel("")
        self.instruction_label.setAlignment(QtCore.Qt.AlignCenter)
        self.instruction_label.setStyleSheet("font-size: 26px;")
        layout.addWidget(self.instruction_label)

        self.stimulus_label = QLabel("")
        self.stimulus_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.stimulus_label)

        self.answer_label = QLabel("")
        self.answer_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.answer_label)

        # legenda klawiszy dla Stroopa (zeby badany nie patrzyl na klawiature)
        self.legend_label = QLabel("")
        self.legend_label.setAlignment(QtCore.Qt.AlignCenter)
        self.legend_label.setStyleSheet("font-size: 22px; color: #b0b0b0; margin-top: 24px;")
        self.legend_label.hide()
        layout.addWidget(self.legend_label)

        # STALY UKLAD EKRANU: elementy maja stala wysokosc i zachowuja miejsce, gdy sa ukryte.
        # Bez tego kazda zmiana bodzca (para liczb -> pusto -> "Blad!" -> litera -> krzyzyk) zmieniala
        # wysokosc etykiet, wyposrodkowany uklad przesuwal sie i ekran "skakal" gora-dol.
        self.clock_label.setFixedHeight(56)
        self.warning_label.setFixedHeight(40)
        self.stimulus_label.setMinimumHeight(300)   # min. (a nie stala): obrazek w relaksie moze byc wiekszy
        self.answer_label.setFixedHeight(70)
        self.legend_label.setFixedHeight(56)
        for widget in (self.hud, self.clock_label, self.warning_label, self.answer_label, self.legend_label):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            widget.setSizePolicy(policy)
        # sprezyny: po pasku u gory i na samym dole - tresc zadania wysrodkowana w pozostalym miejscu.
        # Podklasy dodajace wlasne elementy wstawiaja je przed dolna sprezyne: insert_content(widget)
        layout.insertStretch(1, 1)
        layout.addStretch(1)

        # kropka do podazania wzrokiem - poza ukladem, przesuwana recznie
        self.pursuit_dot = QLabel(self)
        self.pursuit_dot.hide()

        self.clock = QtCore.QElapsedTimer()
        self.end_timer = self.make_timer(self.finish)
        self.step_timer = self.make_timer(self.next_trial)
        self.hide_timer = self.make_timer(self.hide_stimulus)
        self.feedback_timer = self.make_timer(self.clear_answer)
        self.ranking_timer = self.make_timer(self.resume_after_ranking)
        self.frame_timer = QtCore.QTimer()
        self.frame_timer.setTimerType(QtCore.Qt.PreciseTimer)
        self.frame_timer.timeout.connect(self.frame)
        self.sound_timers = []
        self.music = QMediaPlayer(None)
        self.music.mediaStatusChanged.connect(self.music_status)
        self.error_player = QMediaPlayer(None)
        self.error_player.setMedia(QMediaContent(QUrl.fromLocalFile(os.path.abspath(SOUND_ERROR))))
        self.error_player.setVolume(100)

        self.state = "idle"
        self.task = None
        self.kind = None
        self.params = {}
        self.context = {}
        self.duration_ms = 0
        self.trials = []
        self.current = None
        self.pressure_logged = False
        self.halfway_logged = False
        self.in_ranking_pause = False
        self.pause_start_ms = 0
        self.pause_offset_ms = 0
        self.last_pos_log = -1
        self.in_gap = False          # Stroop z liczbami: przerwa po odpowiedzi
        self.current_limit = 0       # Stroop z liczbami: aktualny limit na odpowiedz [ms]
        self.last_score = None       # procent poprawnych z ostatniego zadania (dla okna sesji)

    def insert_content(self, widget, alignment=QtCore.Qt.Alignment()):
        """Dodaje element podklasy do wysrodkowanej czesci ekranu (przed dolna sprezyna)."""
        layout = self.layout()
        layout.insertWidget(layout.count() - 1, widget, 0, alignment)

    @staticmethod
    def make_timer(slot):
        timer = QtCore.QTimer()
        timer.setSingleShot(True)
        timer.setTimerType(QtCore.Qt.PreciseTimer)
        timer.timeout.connect(slot)
        return timer

    def all_timers(self):
        return [
            self.end_timer,
            self.step_timer,
            self.hide_timer,
            self.feedback_timer,
            self.ranking_timer,
            self.frame_timer,
        ] + self.sound_timers

    # ---------- start / koniec ----------

    def start(self, task, context=None):
        """task = wiersz z bazy (id, name, type, path, begin_time, end_time, ...)."""
        self.task = task
        self.context = context or {}
        self.kind, self.params = builtin_tasks.parse_path(task[3])
        self.duration_ms = builtin_tasks.duration_ms(task[5], 3 * 60 * 1000)
        self.trials = []
        self.current = None
        self.pressure_logged = False
        self.halfway_logged = False
        self.in_ranking_pause = False
        self.pause_start_ms = 0
        self.pause_offset_ms = 0
        self.last_pos_log = -1
        self.in_gap = False
        self.current_limit = 0
        self.last_score = None
        self.hud.hide()
        self.hud_left.setText("")
        self.hud_timer.setText("")
        self.hud_score.setText("")
        self.state = "instruction"
        self.stimulus_label.clear()
        self.stimulus_label.show()
        self.answer_label.setText("")
        self.answer_label.show()
        self.clock_label.setText("")
        self.warning_label.setText("")
        self.warning_label.hide()
        self.ranking_label.setText("")
        self.ranking_label.hide()
        self.legend_label.setText("")
        self.legend_label.hide()
        self.pursuit_dot.hide()
        screen = self.context.get("screen")
        if screen is not None:
            # przy dwoch monitorach: zadanie na tym samym ekranie co okno sesji
            self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        if self.context.get("skip_instruction"):
            # instrukcje pokazuje okno sesji (ekran etapu jak w StressInduction)
            self.instruction_label.hide()
            self.begin()
        else:
            self.instruction_label.setText(instruction_text(self.kind, self.params))
            self.instruction_label.show()

    def begin(self):
        self.state = "running"
        self.instruction_label.hide()
        self.clock.start()
        self.log("task_start", expected=self.duration_ms, stimulus=self.task[3])
        self.end_timer.start(self.duration_ms)

        if self.kind == builtin_tasks.REST:
            self.show_rest_display()
            if self.params["music"]:
                self.music.setVolume(100)
                self.start_music(self.params["music"])
            if self.params["startle"]:
                at = random.uniform(self.params["startle_from"], self.params["startle_to"]) * self.duration_ms
                self.schedule_sound(int(at), SOUND_STARTLE, "startle")
        elif self.kind == builtin_tasks.PURSUIT:
            size = self.params["dot"]
            self.pursuit_dot.setFixedSize(size, size)
            self.pursuit_dot.setStyleSheet("background-color: white; border-radius: %dpx;" % (size // 2))
            self.pursuit_dot.show()
            self.pursuit_dot.raise_()
            self.frame()
            self.frame_timer.start(15)
        else:
            if self.kind == builtin_tasks.NBACK:
                if self.params["sounds"] > 0:
                    for at in self.random_moments(self.params["sounds"]):
                        self.schedule_sound(at, SOUND_DISTRACTOR, "distractor")
            elif self.kind == builtin_tasks.STROOP:
                if self.params["mode"] == "number":
                    self.legend_label.setText("←  lewa liczba większa          prawa liczba większa  →")
                else:
                    self.legend_label.setText("1 = CZERWONY     2 = ZIELONY     3 = NIEBIESKI     4 = ŻÓŁTY")
                self.legend_label.show()
                if self.params.get("tick_sound"):
                    self.music.setVolume(35)
                    self.start_music(SOUND_TICK)
            # pasek u gory (etap, proba, czas, procent) i zegar odswiezane co 100 ms
            self.hud.show()
            self.frame_timer.start(100)
            self.next_trial()

    def finish(self, aborted=False):
        if self.state != "running" and not aborted:
            return
        for timer in self.all_timers():
            timer.stop()
        self.sound_timers = []
        self.music.stop()
        self.in_ranking_pause = False
        self.warning_label.hide()
        self.ranking_label.hide()
        self.legend_label.hide()
        self.hud.hide()
        was_running = self.state == "running"
        self.state = "closing"
        if was_running:
            self.close_trial()
        self.log("task_abort" if aborted else "task_end")
        self.state = "idle"
        self.last_score = self.score_percent()
        summary = self.summary()
        if aborted:
            summary[0] = "aborted;" + summary[0]
        self.hide()
        self.task_ended.emit(summary)

    def stop(self):
        """Zatrzymanie z zewnatrz (Reset / Back to menu) - bez emitowania konca zadania."""
        for timer in self.all_timers():
            timer.stop()
        self.sound_timers = []
        self.music.stop()
        self.in_ranking_pause = False
        self.warning_label.hide()
        self.ranking_label.hide()
        self.legend_label.hide()
        self.hud.hide()
        self.state = "idle"
        self.hide()

    # ---------- relaks ----------

    def show_rest_display(self):
        display = self.params["display"]
        pixmap = QPixmap(self.params["image"]) if display == "image" and self.params["image"] else QPixmap()
        if not pixmap.isNull():
            screen_h = self.screen().geometry().height() if self.screen() else 720
            self.stimulus_label.setPixmap(pixmap.scaledToHeight(int(screen_h * 0.6), QtCore.Qt.SmoothTransformation))
            return
        if display == "image":
            print("error: cannot load the relax image", self.params["image"], "- showing a dot")
        if display == "cross":
            self.stimulus_label.setStyleSheet("font-size: 140px; font-weight: bold;")
            self.stimulus_label.setText("+")
        else:
            self.stimulus_label.setStyleSheet("font-size: 40px;")
            self.stimulus_label.setText("●")

    def start_music(self, path):
        self.music.setMedia(QMediaContent(QUrl.fromLocalFile(os.path.abspath(path))))
        self.music.play()
        self.log("music_start", stimulus=os.path.basename(path))

    def music_status(self, status):
        # zapetlenie muzyki do konca etapu
        if status == QMediaPlayer.EndOfMedia and self.state == "running" and self.kind in (builtin_tasks.REST, builtin_tasks.STROOP):
            self.music.setPosition(0)
            self.music.play()

    # ---------- podazanie wzrokiem / zegar / ranking ----------

    def frame(self):
        if self.state != "running" or self.in_ranking_pause:
            return
        t = self.clock.elapsed()
        if self.kind == builtin_tasks.PURSUIT:
            w, h = self.width(), self.height()
            phase = 2 * math.pi * t / self.params["period"]
            amp = self.params["amplitude"]
            x = w / 2 + amp * w * math.sin(phase)
            y = h / 2 + (amp * h * math.cos(phase) if self.params["pattern"] == "circle" else 0)
            size = self.params["dot"]
            self.pursuit_dot.move(int(x - size / 2), int(y - size / 2))
            interval = 1000 / max(1, self.params["log_hz"])
            if self.last_pos_log < 0 or t - self.last_pos_log >= interval:
                self.last_pos_log = t
                self.log("target_pos", t_ms=t, x_px=int(x), y_px=int(y),
                         stimulus="%.3f" % (x / w), expected="%.3f" % (y / h))
            return
        if self.kind == builtin_tasks.NBACK:
            if self.params["clock"] and self.in_pressure_phase():
                remaining = max(0, self.duration_ms - t)
                seconds = (remaining + 999) // 1000
                self.clock_label.setText("%d:%02d" % (seconds // 60, seconds % 60))
        elif self.kind == builtin_tasks.STROOP:
            if self.params["mid_message"] and not self.halfway_logged and t >= self.duration_ms / 2:
                self.show_halfway_ranking(t)
                return
            if self.params["clock"]:
                remaining = max(0, (self.duration_ms + self.pause_offset_ms) - t)
                seconds = (remaining + 999) // 1000
                self.clock_label.setText("%d:%02d" % (seconds // 60, seconds % 60))
        self.update_hud(t)

    def update_hud(self, t):
        """Pasek jak w StressInduction: etap i proba, czas na odpowiedz, procent poprawnych."""
        stage = self.context.get("stage")
        stage_count = self.context.get("stage_count")
        left = "Etap %s z %s     " % (stage, stage_count) if stage and stage_count else ""
        self.hud_left.setText(left + "Próba: %d" % len(self.trials))

        # odliczanie czasu na odpowiedz - tylko tam, gdzie odpowiedz jest wymagana w kazdej probie z limitem
        timer_text = ""
        trial = self.current
        if self.kind == builtin_tasks.STROOP and self.params["trial_timer"] and trial is not None \
                and trial["response"] == "" and not self.in_gap:
            limit = self.current_limit if self.params["mode"] == "number" else self.params["isi"]
            if limit > 0:
                left_ms = max(0, limit - (t - trial["onset_ms"]))
                timer_text = "Zostało czasu: %.1f s" % (left_ms / 1000.0)
        self.hud_timer.setText(timer_text)

        score = self.score_percent() if self.params.get("score") else None
        self.hud_score.setText("Poprawne: %d%%" % round(score) if score is not None else
                               ("Poprawne: 100%" if self.params.get("score") else ""))

    def show_halfway_ranking(self, t):
        self.halfway_logged = True
        self.in_ranking_pause = True
        self.pause_start_ms = t
        self.end_timer.stop()
        self.step_timer.stop()
        self.hide_timer.stop()
        self.feedback_timer.stop()
        self.close_trial()

        self.clock_label.setText("")
        self.stimulus_label.hide()
        self.answer_label.hide()
        self.legend_label.hide()
        self.hud.hide()

        self.log("phase", stimulus="halfway_ranking_start", expected=int(t))
        self.ranking_label.setText(RANKING_TEXT)
        self.ranking_label.show()
        self.ranking_timer.start(RANKING_PAUSE_MS)

    def resume_after_ranking(self):
        if self.state != "running":
            return
        self.in_ranking_pause = False
        now_t = self.clock.elapsed()
        self.pause_offset_ms += now_t - self.pause_start_ms
        self.log("phase", stimulus="halfway_ranking_end", expected=int(now_t))

        self.ranking_label.hide()
        self.stimulus_label.show()
        self.answer_label.show()
        self.legend_label.show()
        self.hud.show()

        self.warning_label.setText("Twoja obecna pozycja: 10/12 miejsce – wynik poniżej średniej!")
        self.warning_label.show()

        remaining = max(1000, (self.duration_ms + self.pause_offset_ms) - now_t)
        self.end_timer.start(remaining)
        self.next_trial()

    def in_pressure_phase(self):
        """Faza presji N-back: ostatnie `fast_last` sekund (albo cale zadanie, gdy fast_last = 0)."""
        if self.kind != builtin_tasks.NBACK:
            return False
        fast_last = self.params["fast_last"] * 1000
        return fast_last == 0 or self.clock.elapsed() >= self.duration_ms - fast_last

    # ---------- dzwieki ----------

    def random_moments(self, count):
        """count losowych chwil w srodkowych 80% zadania, co najmniej 10 s od siebie."""
        lo, hi = 0.1 * self.duration_ms, 0.9 * self.duration_ms
        for _ in range(200):
            moments = sorted(random.uniform(lo, hi) for _ in range(count))
            if all(b - a >= 10000 for a, b in zip(moments, moments[1:])):
                return [int(m) for m in moments]
        return [int(lo + (hi - lo) * (i + 0.5) / count) for i in range(count)]

    def schedule_sound(self, at_ms, path, label):
        timer = self.make_timer(lambda: self.play_sound(path, label))
        timer.start(at_ms)
        self.sound_timers.append(timer)

    def play_sound(self, path, label):
        QtMultimedia.QSound.play(path)
        self.log("sound", stimulus=label, expected=os.path.basename(path))

    # ---------- proby ----------

    def next_trial(self):
        if self.in_ranking_pause:
            return
        if self.kind == builtin_tasks.STROOP and self.params["mode"] == "number":
            # Stroop z liczbami ma wlasne tempo (odpowiedz -> przerwa -> kolejna para)
            self.number_trial(len(self.trials))
            return
        self.close_trial()
        idx = len(self.trials)
        if self.kind == builtin_tasks.NBACK:
            stimulus, is_target = self.nback_stimulus(idx)
            isi = self.params["isi"]
            if self.params["fast_last"] and self.in_pressure_phase():
                isi = self.params["isi_fast"]
                if not self.pressure_logged:
                    self.pressure_logged = True
                    self.log("phase", stimulus="fast", expected=isi)
            self.current = {"trial": idx + 1, "stimulus": stimulus, "expected": "target" if is_target else "",
                            "isi_ms": isi, "response": "", "rt_ms": ""}
            font = "font-size: 140px; font-weight: bold;"
        elif self.kind == builtin_tasks.STROOP:
            word_text, ink_hex, expected_code, stimulus_desc = self.stroop_stimulus()
            isi = self.params["isi"]
            self.current = {
                "trial": idx + 1,
                "stimulus": stimulus_desc,
                "expected": expected_code,
                "isi_ms": isi,
                "response": "",
                "rt_ms": "",
            }
            self.stimulus_label.setStyleSheet("font-size: 120px; font-weight: bold; color: %s;" % ink_hex)
            self.stimulus_label.setText(word_text)
            self.current["onset_ms"] = self.clock.elapsed()
            self.current["onset_epoch"] = int(time.time() * 1000)
            self.trials.append(self.current)
            self.hide_timer.start(self.params["show"])
            self.step_timer.start(isi)
            return
        else:
            digit = random.randint(1, 9)
            first_half = self.clock.elapsed() < self.duration_ms / 2
            isi = self.params["isi1"] if first_half else self.params["isi2"]
            if not first_half and not self.pressure_logged:
                self.pressure_logged = True
                self.log("phase", stimulus="level2", expected=isi)
            previous = self.trials[-1]["stimulus"] if self.trials else None
            expected = str(int(previous) + digit) if previous else ""
            self.current = {"trial": idx + 1, "stimulus": str(digit), "expected": expected,
                            "isi_ms": isi, "response": "", "rt_ms": "", "buffer": ""}
            font = "font-size: 140px; font-weight: bold;"
            self.clear_answer()

        self.stimulus_label.setStyleSheet(font)
        self.stimulus_label.setText(self.current["stimulus"])
        self.current["onset_ms"] = self.clock.elapsed()
        self.current["onset_epoch"] = int(time.time() * 1000)
        self.trials.append(self.current)
        self.hide_timer.start(self.params["show"])
        self.step_timer.start(isi)

    def hide_stimulus(self):
        """Koniec pokazywania bodzca: pusty ekran albo krzyzyk "×" (N-back z fixation=1)."""
        if self.kind == builtin_tasks.NBACK and self.params.get("fixation"):
            self.stimulus_label.setStyleSheet("font-size: 90px; font-weight: bold;")
            self.stimulus_label.setText("×")
        else:
            self.stimulus_label.setText("")

    # ---------- Stroop z liczbami ----------

    def number_limit(self, idx):
        """Limit na odpowiedz dla proby idx: od limit_start co step_every prob krotszy o limit_step."""
        start = self.params["limit_start"]
        if start <= 0:
            return 0
        return max(self.params["limit_min"], start - self.params["limit_step"] * (idx // self.params["step_every"]))

    def number_trial(self, idx):
        """Para liczb o roznej wielkosci; odpowiedz = strona liczby o WIEKSZEJ WARTOSCI.
        Wywolywane przez step_timer: po odpowiedzi (koniec przerwy) albo po uplywie limitu."""
        if self.current is not None and self.current["response"] == "" and not self.in_gap:
            # limit minal bez odpowiedzi: zapis bledu, krotka przerwa, potem kolejna para
            self.close_trial()
            self.stimulus_label.setText("")
            self.in_gap = True
            self.step_timer.start(self.params["gap"])
            return
        self.close_trial()
        self.in_gap = False

        # parametr digits: 1 -> liczby 1-9, 2 -> 10-99 (dwie rozne liczby o tej samej liczbie cyfr)
        digits = max(1, min(3, self.params.get("digits", 1)))
        left, right = random.sample(range(1 if digits == 1 else 10 ** (digits - 1), 10 ** digits), 2)
        larger_side = "left" if left > right else "right"
        congruent = random.random() < self.params["congruent"]
        # zgodna: wieksza wartosc wieksza czcionka; niezgodna: wieksza wartosc mniejsza czcionka
        big_side = larger_side if congruent else ("right" if larger_side == "left" else "left")
        left_size = NUMBER_FONT_BIG if big_side == "left" else NUMBER_FONT_SMALL
        right_size = NUMBER_FONT_BIG if big_side == "right" else NUMBER_FONT_SMALL

        limit = self.number_limit(idx)
        if limit != self.current_limit:
            self.log("phase", stimulus="limit", expected=limit)
        self.current_limit = limit
        self.current = {"trial": idx + 1,
                        "stimulus": "%d|%d|%s" % (left, right, "zgodna" if congruent else "niezgodna"),
                        "expected": larger_side, "isi_ms": limit, "response": "", "rt_ms": ""}
        self.stimulus_label.setStyleSheet("font-weight: bold;")
        self.stimulus_label.setText(
            "<span style='font-size:%dpx'>%d</span>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
            "<span style='font-size:%dpx'>%d</span>" % (left_size, left, right_size, right))
        self.current["onset_ms"] = self.clock.elapsed()
        self.current["onset_epoch"] = int(time.time() * 1000)
        self.trials.append(self.current)
        if limit > 0:
            self.step_timer.start(limit)

    def stroop_stimulus(self):
        ink_name, ink_hex, _, expected_code = random.choice(STROOP_COLORS)
        if random.random() < self.params["congruent"]:
            word_name = ink_name
        else:
            word_name = random.choice([c[0] for c in STROOP_COLORS if c[0] != ink_name])
        return word_name, ink_hex, expected_code, "%s|%s" % (word_name, ink_name)

    def nback_stimulus(self, idx):
        n = self.params["n"]
        if n == 0:
            target = self.params["target"]
            if random.random() < self.params["targets"]:
                return target, True
            return random.choice(LETTERS), False
        if idx < n:
            return random.choice(LETTERS), False
        reference = self.trials[idx - n]["stimulus"]
        if random.random() < self.params["targets"]:
            return reference, True
        return random.choice([c for c in LETTERS if c != reference]), False

    def respond(self, value):
        trial = self.current
        if trial is None or trial["response"] != "":
            return
        trial["response"] = value
        trial["rt_ms"] = self.clock.elapsed() - trial["onset_ms"]
        if self.kind == builtin_tasks.NBACK and trial["expected"] != "target":
            self.error_feedback("false_alarm")
        elif self.kind == builtin_tasks.STROOP:
            self.stimulus_label.setText("")
            if trial["response"] != trial["expected"]:
                self.error_feedback("wrong_answer" if self.params["mode"] == "number" else "wrong_color")
            if self.params["mode"] == "number":
                # po odpowiedzi krotka przerwa i kolejna para liczb
                self.in_gap = True
                self.step_timer.stop()
                self.step_timer.start(self.params["gap"])

    def play_error_sound(self):
        self.error_player.setPosition(0)
        self.error_player.play()

    def error_feedback(self, reason):
        if self.kind == builtin_tasks.NBACK:
            if not self.in_pressure_phase() or not (self.params["feedback"] or self.params["error_sound"]):
                return
            if self.params["error_sound"]:
                self.play_error_sound()
            if self.params["feedback"]:
                self.answer_label.setStyleSheet("font-size: 48px; color: #ff6b6b; font-weight: bold;")
                self.answer_label.setText("Błąd!")
                self.feedback_timer.start(700)
            self.log("feedback", stimulus=reason)
        elif self.kind == builtin_tasks.STROOP:
            if self.params["error_sound"]:
                self.play_error_sound()
            if self.params["feedback"]:
                self.answer_label.setStyleSheet("font-size: 44px; color: #ff6b6b; font-weight: bold;")
                self.answer_label.setText("Za wolno!" if reason == "timeout" else "Błąd!")
                self.feedback_timer.start(700)
            self.log("feedback", stimulus=reason)

    def clear_answer(self):
        self.answer_label.setStyleSheet("font-size: 48px; color: #9a9a9a;")
        self.answer_label.setText("")

    def close_trial(self):
        trial = self.current
        if trial is None:
            return
        self.current = None
        if self.state == "closing" and trial["response"] == "":
            # proba przerwana koncem etapu - nie liczymy jej jako bledu
            trial["correct"] = "cut_by_end"
        elif self.kind == builtin_tasks.NBACK:
            pressed = trial["response"] != ""
            is_target = trial["expected"] == "target"
            trial["correct"] = {(True, True): "hit", (True, False): "miss",
                                (False, True): "false_alarm", (False, False): "correct_rejection"}[(is_target, pressed)]
            if trial["correct"] == "miss" and self.state == "running":
                self.error_feedback("miss")
        elif self.kind == builtin_tasks.STROOP:
            if trial["response"] == "":
                trial["correct"] = "no_response"
                if self.state == "running":
                    self.error_feedback("timeout")
            else:
                trial["correct"] = "1" if trial["response"] == trial["expected"] else "0"
        else:
            if trial["expected"] == "":
                trial["correct"] = "first_digit"
            elif trial["response"] == "":
                trial["correct"] = "no_response"
            else:
                trial["correct"] = "1" if trial["response"] == trial["expected"] else "0"
        self.log("trial", epoch_ms=trial["onset_epoch"], t_ms=trial["onset_ms"], trial=trial["trial"],
                 stimulus=trial["stimulus"], expected=trial["expected"], response=trial["response"],
                 correct=trial["correct"], rt_ms=trial["rt_ms"], isi_ms=trial["isi_ms"])

    def score_percent(self):
        """Procent poprawnych z zamknietych prob (None, gdy zadanie nie jest punktowane albo brak prob).
        N-back: trafienia + poprawne pominiecia; Stroop/PASAT: poprawne odpowiedzi (brak odpowiedzi = blad)."""
        if self.kind == builtin_tasks.NBACK:
            closed = [t for t in self.trials if t.get("correct") in
                      ("hit", "miss", "false_alarm", "correct_rejection")]
            good = sum(t["correct"] in ("hit", "correct_rejection") for t in closed)
        elif self.kind in (builtin_tasks.STROOP, builtin_tasks.PASAT):
            closed = [t for t in self.trials if t.get("correct") in ("1", "0", "no_response")]
            good = sum(t["correct"] == "1" for t in closed)
        else:
            return None
        return 100.0 * good / len(closed) if closed else None

    def summary(self):
        """Dwie wartosci do glownego CSV (kolumny 11-12)."""
        if self.kind == builtin_tasks.NBACK:
            hits = sum(t.get("correct") == "hit" for t in self.trials)
            targets = sum(t["expected"] == "target" for t in self.trials)
            false_alarms = sum(t.get("correct") == "false_alarm" for t in self.trials)
            rts = [t["rt_ms"] for t in self.trials if t.get("correct") == "hit"]
            mean_rt = round(sum(rts) / len(rts)) if rts else "-"
            return ["hits=%d/%d;false_alarms=%d" % (hits, targets, false_alarms), "mean_rt_ms=%s" % mean_rt]
        if self.kind == builtin_tasks.STROOP:
            scored = [t for t in self.trials if t.get("correct") in ("1", "0", "no_response")]
            correct = sum(t["correct"] == "1" for t in scored)
            rts = [t["rt_ms"] for t in scored if t.get("correct") == "1"]
            mean_rt = round(sum(rts) / len(rts)) if rts else "-"
            return ["correct=%d/%d" % (correct, len(scored)), "mean_rt_ms=%s" % mean_rt]
        if self.kind == builtin_tasks.PASAT:
            scored = [t for t in self.trials if t.get("correct") in ("1", "0", "no_response")]
            correct = sum(t["correct"] == "1" for t in scored)
            missing = sum(t["correct"] == "no_response" for t in scored)
            return ["correct=%d/%d" % (correct, len(scored)), "no_response=%d" % missing]
        return ["empty", "empty"]

    # ---------- klawiatura ----------

    def keyPressEvent(self, event):
        key = event.key()
        if key == QtCore.Qt.Key_Escape and self.state in ("instruction", "running"):
            self.finish(aborted=True)
        elif self.state == "instruction" and key == QtCore.Qt.Key_Space:
            self.begin()
        elif self.state == "running" and not self.in_ranking_pause and self.current is not None:
            if self.kind == builtin_tasks.NBACK and key == QtCore.Qt.Key_Space and not event.isAutoRepeat():
                self.respond("space")
            elif self.kind == builtin_tasks.STROOP and self.params["mode"] == "number":
                if key in NUMBER_KEY_MAP and not event.isAutoRepeat() and not self.in_gap:
                    self.respond(NUMBER_KEY_MAP[key])
            elif self.kind == builtin_tasks.STROOP and key in STROOP_KEY_MAP and not event.isAutoRepeat():
                self.respond(STROOP_KEY_MAP[key])
            elif self.kind == builtin_tasks.PASAT:
                self.pasat_key(key)

    def pasat_key(self, key):
        trial = self.current
        if trial["response"] != "" or trial["expected"] == "":
            return
        if key == QtCore.Qt.Key_Backspace:
            trial["buffer"] = trial["buffer"][:-1]
        elif key in DIGIT_KEYS:
            trial["buffer"] += DIGIT_KEYS[key]
        else:
            return
        self.answer_label.setText(trial["buffer"])
        # wynik to 2..18, wiec "1" zawsze czeka na druga cyfre; reszta jest zatwierdzana od razu
        if trial["buffer"] and (trial["buffer"] != "1" or len(trial["buffer"]) >= 2):
            self.respond(trial["buffer"])

    # ---------- zapis ----------

    def log(self, event, **fields):
        row = {
            "user": self.context.get("user_id", ""),
            "task_no": self.context.get("task_no", ""),
            "task_name": self.task[1] if self.task else "",
            "kind": self.kind,
            "event": event,
            "epoch_ms": int(time.time() * 1000),
            "t_ms": self.clock.elapsed() if self.clock.isValid() else "",
        }
        for key in CONTEXT_FIELDS:
            row[key] = self.context.get(key, "")
        row.update(fields)
        row["system_time"] = datetime.fromtimestamp(row["epoch_ms"] / 1000).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        path = self.context.get("trials_csv", TRIALS_CSV)
        prepare_trials_file(path)
        with open(path, "a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=TRIALS_HEADER, extrasaction="ignore")
            if os.path.getsize(path) == 0:
                writer.writeheader()
            writer.writerow(row)


def prepare_trials_file(path):
    """Jesli istniejacy plik ma stary naglowek (inne kolumny), odloz go jako *_old_<data>.csv."""
    if path in _checked_files:
        return
    _checked_files.add(path)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        open(path, "a").close()
        return
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    if header != TRIALS_HEADER:
        root, ext = os.path.splitext(path)
        os.replace(path, "%s_old_%s%s" % (root, datetime.now().strftime("%Y%m%d_%H%M%S"), ext))
        open(path, "a").close()
