"""Uciekajace i zmniejszajace sie kwadraty (test glowny, ok. 3 min).

Kwadrat pojawia sie w losowym miejscu ekranu. Trzeba go kliknac mysza, zanim zniknie.
Co `step_every` prob kwadrat jest mniejszy (`size_step`) i krocej widoczny (`visible_step`).
Pudlo (klikniecie obok) albo brak klikniecia = blad: dzwiek i komunikat.

Opcja `flee` (parametr w builtin_tasks.py, domyslnie 0): kwadrat UCIEKA przed kursorem - gdy kursor
zblizy sie na `flee_radius` px, kwadrat odskakuje w inne miejsce (najwyzej `flee_max` razy w probie).

Dziedziczy po BuiltinTaskWidget: timery, pasek u gory, zapis do trials.csv i koniec etapu sa wspolne.
Zapis proby: stimulus = "x,y,bok" kwadratu, response = hit / miss, x_px/y_px = miejsce klikniecia,
correct = 1 (trafiony), 0 (pudlo), no_response (nie zdazyl), cut_by_end (przerwany koncem etapu).
"""
import math
import random
import time

from PyQt5 import QtCore
from PyQt5.QtWidgets import QLabel, QApplication

from src.model import builtin_tasks
from src.view.measurement_page_components.builtin_task_widget import BuiltinTaskWidget

SQUARE_COLOR = "#c8c8c8"   # jasnoszary - widoczny na ciemnym tle, ale bez ostrego blysku (zrenica)
TOP_MARGIN = 140           # kwadraty nie wchodza na pasek u gory ekranu
SIDE_MARGIN = 40


class SquaresTaskWidget(BuiltinTaskWidget):
    def __init__(self):
        super(SquaresTaskWidget, self).__init__()
        self.square = QLabel(self)
        self.square.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        self.square.hide()
        self.setMouseTracking(True)
        self.flee_count = 0
        # pasek (etap, proba, czas, procent) przy gornej krawedzi - srodek ekranu zostaje dla kwadratow
        self.layout().setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignHCenter)

    # ---------- start / koniec ----------

    def begin(self):
        self.setCursor(QtCore.Qt.ArrowCursor)
        super(SquaresTaskWidget, self).begin()   # wspolny start: zapis task_start, pasek, pierwsza proba

    def finish(self, aborted=False):
        self.square.hide()
        self.setCursor(QtCore.Qt.BlankCursor)
        super(SquaresTaskWidget, self).finish(aborted)

    def stop(self):
        self.square.hide()
        self.setCursor(QtCore.Qt.BlankCursor)
        super(SquaresTaskWidget, self).stop()

    # ---------- proby ----------

    def level_values(self, idx):
        level = idx // self.params["step_every"]
        size = max(self.params["size_min"], self.params["size_start"] - self.params["size_step"] * level)
        visible = max(self.params["visible_min"], self.params["visible_start"] - self.params["visible_step"] * level)
        return size, visible

    def random_position(self, size, avoid=None, min_dist=0):
        """Losowe miejsce na ekranie (pod paskiem); opcjonalnie daleko od punktu `avoid`.
        Rozmiar bierzemy z ekranu, bo zaraz po showFullScreen() okno moze jeszcze miec stary rozmiar."""
        screen = self.screen() or QApplication.primaryScreen()
        w, h = screen.geometry().width(), screen.geometry().height()
        x_max = max(SIDE_MARGIN, w - size - SIDE_MARGIN)
        y_max = max(TOP_MARGIN, h - size - SIDE_MARGIN)
        for _ in range(50):
            x, y = random.randint(SIDE_MARGIN, x_max), random.randint(TOP_MARGIN, y_max)
            if avoid is None or math.hypot(x + size / 2 - avoid.x(), y + size / 2 - avoid.y()) >= min_dist:
                break
        return x, y

    def next_trial(self):
        if self.in_ranking_pause:
            return
        if self.current is not None and self.current["response"] == "" and not self.in_gap:
            # czas minal bez klikniecia: zapis bledu, krotka przerwa, potem kolejny kwadrat
            self.close_trial()
            self.square.hide()
            self.in_gap = True
            self.step_timer.start(self.params["gap"])
            return
        self.close_trial()
        self.in_gap = False

        idx = len(self.trials)
        size, visible = self.level_values(idx)
        if visible != self.current_limit:
            self.log("phase", stimulus="limit", expected=visible)
        self.current_limit = visible
        x, y = self.random_position(size)
        self.square.setGeometry(x, y, size, size)
        self.square.setStyleSheet("background-color: %s; border-radius: 4px;" % SQUARE_COLOR)
        self.square.show()
        self.square.raise_()
        self.flee_count = 0
        self.current = {"trial": idx + 1, "stimulus": "%d,%d,%d" % (x, y, size), "expected": "hit",
                        "isi_ms": visible, "response": "", "rt_ms": "", "x_px": "", "y_px": "",
                        "onset_ms": self.clock.elapsed(), "onset_epoch": int(time.time() * 1000)}
        self.trials.append(self.current)
        self.step_timer.start(visible)

    def mousePressEvent(self, event):
        trial = self.current
        if self.state != "running" or trial is None or self.in_gap or trial["response"] != "" \
                or event.button() != QtCore.Qt.LeftButton:
            return
        pos = event.pos()
        hit = self.square.geometry().contains(pos)
        trial["response"] = "hit" if hit else "miss"
        trial["rt_ms"] = self.clock.elapsed() - trial["onset_ms"]
        trial["x_px"], trial["y_px"] = pos.x(), pos.y()
        self.square.hide()
        if not hit:
            self.error_feedback("miss_click")
        # po kliknieciu krotka przerwa i kolejny kwadrat
        self.in_gap = True
        self.step_timer.stop()
        self.step_timer.start(self.params["gap"])

    def mouseMoveEvent(self, event):
        """Opcja flee: kwadrat odskakuje, gdy kursor sie zbliza."""
        trial = self.current
        if not self.params.get("flee") or self.state != "running" or trial is None or self.in_gap \
                or trial["response"] != "" or self.flee_count >= self.params["flee_max"]:
            return
        center = self.square.geometry().center()
        if math.hypot(center.x() - event.pos().x(), center.y() - event.pos().y()) > self.params["flee_radius"]:
            return
        size = self.square.width()
        x, y = self.random_position(size, avoid=event.pos(), min_dist=2 * self.params["flee_radius"])
        self.square.move(x, y)
        self.flee_count += 1
        self.log("flee", trial=trial["trial"], stimulus="%d,%d,%d" % (x, y, size), x_px=event.pos().x(),
                 y_px=event.pos().y())

    def close_trial(self):
        trial = self.current
        if trial is None:
            return
        self.current = None
        if self.state == "closing" and trial["response"] == "":
            trial["correct"] = "cut_by_end"
        elif trial["response"] == "":
            trial["correct"] = "no_response"
            if self.state == "running":
                self.error_feedback("timeout")
        else:
            trial["correct"] = "1" if trial["response"] == "hit" else "0"
        self.log("trial", epoch_ms=trial["onset_epoch"], t_ms=trial["onset_ms"], trial=trial["trial"],
                 stimulus=trial["stimulus"], expected=trial["expected"], response=trial["response"],
                 correct=trial["correct"], rt_ms=trial["rt_ms"], isi_ms=trial["isi_ms"],
                 x_px=trial["x_px"], y_px=trial["y_px"])

    def error_feedback(self, reason):
        if self.kind != builtin_tasks.SQUARES:
            return super(SquaresTaskWidget, self).error_feedback(reason)
        if self.params["error_sound"]:
            self.play_error_sound()
        if self.params["feedback"]:
            self.answer_label.setStyleSheet("font-size: 44px; color: #ff6b6b; font-weight: bold;")
            self.answer_label.setText("Za wolno!" if reason == "timeout" else "Pudło!")
            self.feedback_timer.start(700)
        self.log("feedback", stimulus=reason)

    # ---------- wynik i pasek ----------

    def score_percent(self):
        closed = [t for t in self.trials if t.get("correct") in ("1", "0", "no_response")]
        if not closed:
            return None
        return 100.0 * sum(t["correct"] == "1" for t in closed) / len(closed)

    def summary(self):
        closed = [t for t in self.trials if t.get("correct") in ("1", "0", "no_response")]
        hits = [t for t in closed if t["correct"] == "1"]
        mean_rt = round(sum(t["rt_ms"] for t in hits) / len(hits)) if hits else "-"
        return ["hits=%d/%d" % (len(hits), len(closed)), "mean_rt_ms=%s" % mean_rt]

    def update_hud(self, t):
        super(SquaresTaskWidget, self).update_hud(t)
        trial = self.current
        if self.params["trial_timer"] and trial is not None and trial["response"] == "" and not self.in_gap:
            left_ms = max(0, self.current_limit - (t - trial["onset_ms"]))
            self.hud_timer.setText("Zostało czasu: %.1f s" % (left_ms / 1000.0))
        else:
            self.hud_timer.setText("")
