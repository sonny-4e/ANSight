"""Okno pelnoekranowe uruchamiajace zadania wbudowane: relaks, N-back, podazanie wzrokiem, PASAT wzrokowy.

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
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout

from src.model import builtin_tasks

TRIALS_CSV = "resources/trials.csv"
TRIALS_HEADER = ["user", "task_no", "task_name", "kind", "event", "epoch_ms", "system_time", "t_ms",
                 "trial", "stimulus", "expected", "response", "correct", "rt_ms", "isi_ms", "x_px", "y_px"]

SOUND_DISTRACTOR = "resources/calibration_resources/alarm_2.wav"
SOUND_STARTLE = "resources/calibration_resources/alarm2sec.wav"

# litery dla N-back (bez X - X jest celem w 0-back)
LETTERS = "BCDFGHJKLMNPRSTVZ"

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

        layout = QVBoxLayout()
        self.setLayout(layout)
        layout.setAlignment(QtCore.Qt.AlignCenter)

        # zegar odliczajacy (faza presji w N-back) - u gory ekranu
        self.clock_label = QLabel("")
        self.clock_label.setAlignment(QtCore.Qt.AlignCenter)
        self.clock_label.setStyleSheet("font-size: 44px; color: #c8c8c8;")
        layout.addWidget(self.clock_label)

        self.instruction_label = QLabel("")
        self.instruction_label.setAlignment(QtCore.Qt.AlignCenter)
        self.instruction_label.setStyleSheet("font-size: 28px;")
        layout.addWidget(self.instruction_label)

        self.stimulus_label = QLabel("")
        self.stimulus_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.stimulus_label)

        self.answer_label = QLabel("")
        self.answer_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.answer_label)

        # kropka do podazania wzrokiem - poza ukladem, przesuwana recznie
        self.pursuit_dot = QLabel(self)
        self.pursuit_dot.hide()

        self.clock = QtCore.QElapsedTimer()
        self.end_timer = self.make_timer(self.finish)
        self.step_timer = self.make_timer(self.next_trial)
        self.hide_timer = self.make_timer(lambda: self.stimulus_label.setText(""))
        self.feedback_timer = self.make_timer(self.clear_answer)
        self.frame_timer = QtCore.QTimer()
        self.frame_timer.setTimerType(QtCore.Qt.PreciseTimer)
        self.frame_timer.timeout.connect(self.frame)
        self.sound_timers = []
        self.music = QMediaPlayer(None)
        self.music.mediaStatusChanged.connect(self.music_status)

        self.state = "idle"
        self.task = None
        self.kind = None
        self.params = {}
        self.context = {}
        self.duration_ms = 0
        self.trials = []
        self.current = None
        self.pressure_logged = False
        self.last_pos_log = -1

    @staticmethod
    def make_timer(slot):
        timer = QtCore.QTimer()
        timer.setSingleShot(True)
        timer.setTimerType(QtCore.Qt.PreciseTimer)
        timer.timeout.connect(slot)
        return timer

    def all_timers(self):
        return [self.end_timer, self.step_timer, self.hide_timer, self.feedback_timer, self.frame_timer] \
            + self.sound_timers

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
        self.last_pos_log = -1
        self.state = "instruction"
        self.stimulus_label.clear()
        self.answer_label.setText("")
        self.clock_label.setText("")
        self.pursuit_dot.hide()
        self.instruction_label.setText(instruction_text(self.kind, self.params))
        self.instruction_label.show()
        self.showFullScreen()
        self.activateWindow()
        self.setFocus()

    def begin(self):
        self.state = "running"
        self.instruction_label.hide()
        self.clock.start()
        self.log("task_start", expected=self.duration_ms, stimulus=self.task[3])
        self.end_timer.start(self.duration_ms)

        if self.kind == builtin_tasks.REST:
            self.show_rest_display()
            if self.params["music"]:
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
                if self.params["clock"]:
                    self.frame_timer.start(200)
            self.next_trial()

    def finish(self, aborted=False):
        if self.state != "running" and not aborted:
            return
        for timer in self.all_timers():
            timer.stop()
        self.sound_timers = []
        self.music.stop()
        if self.state == "running":
            self.close_trial()
        self.log("task_abort" if aborted else "task_end")
        self.state = "idle"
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
        if status == QMediaPlayer.EndOfMedia and self.state == "running" and self.kind == builtin_tasks.REST:
            self.music.setPosition(0)
            self.music.play()

    # ---------- podazanie wzrokiem / zegar ----------

    def frame(self):
        if self.state != "running":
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
        elif self.kind == builtin_tasks.NBACK and self.in_pressure_phase():
            remaining = max(0, self.duration_ms - t)
            seconds = (remaining + 999) // 1000
            self.clock_label.setText("%d:%02d" % (seconds // 60, seconds % 60))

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

    def error_feedback(self, reason):
        if self.kind == builtin_tasks.NBACK and self.params["feedback"] and self.in_pressure_phase():
            self.answer_label.setStyleSheet("font-size: 48px; color: #ff6b6b; font-weight: bold;")
            self.answer_label.setText("Błąd!")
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
        if self.kind == builtin_tasks.NBACK:
            pressed = trial["response"] != ""
            is_target = trial["expected"] == "target"
            trial["correct"] = {(True, True): "hit", (True, False): "miss",
                                (False, True): "false_alarm", (False, False): "correct_rejection"}[(is_target, pressed)]
            if trial["correct"] == "miss" and self.state == "running":
                self.error_feedback("miss")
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

    def summary(self):
        """Dwie wartosci do glownego CSV (kolumny 11-12)."""
        if self.kind == builtin_tasks.NBACK:
            hits = sum(t.get("correct") == "hit" for t in self.trials)
            targets = sum(t["expected"] == "target" for t in self.trials)
            false_alarms = sum(t.get("correct") == "false_alarm" for t in self.trials)
            rts = [t["rt_ms"] for t in self.trials if t.get("correct") == "hit"]
            mean_rt = round(sum(rts) / len(rts)) if rts else "-"
            return ["hits=%d/%d;false_alarms=%d" % (hits, targets, false_alarms), "mean_rt_ms=%s" % mean_rt]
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
        elif self.state == "running" and self.current is not None:
            if self.kind == builtin_tasks.NBACK and key == QtCore.Qt.Key_Space and not event.isAutoRepeat():
                self.respond("space")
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
