"""Okno prowadzace kalibracje albo test glowny (przebieg z src/model/study.py).

Wyglad jak w StressInduction, ale na ciemnym tle (stala jasnosc ekranu - wazne dla zrenicy):
  - przed kazdym etapem ekran: "Etap 2 z 8", nazwa etapu, czas trwania, numerowana instrukcja w ramce,
    minimalny wynik (dla etapow punktowanych) i "Nacisnij SPACJE, aby rozpoczac etap",
  - na koncu testu glownego: wyniki procentowe etapow punktowanych na zielono/czerwono,
    a potem wyjasnienie, ze ranking i komunikaty byly falszywe.

Klawisze prowadzacego: Esc w trakcie zadania - pomija zadanie; Esc dwa razy na ekranie etapu - przerywa
badanie; Esc na ekranie koncowym - powrot do ekranu startowego.
"""
import html
import os
import time

from PyQt5 import QtCore
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout

from src.model import builtin_tasks, results, study
from src.view.measurement_page_components.builtin_task_widget import BuiltinTaskWidget, BACKGROUND, FOREGROUND
from src.view.measurement_page_components.video_widget import VideoWidget
from src.view.measurement_page_components.squares_task_widget import SquaresTaskWidget
from src.view.measurement_page_components.reading_task_widget import ReadingTaskWidget

GOOD = "#5cd65c"
BAD = "#ff5252"
QUIET = "#b0b0b0"

STYLE = """
QWidget#session { background-color: %(bg)s; }
QLabel { color: %(fg)s; font-family: Arial; background: transparent; }
QLabel#header { font-size: 26px; color: %(quiet)s; }
QLabel#title { font-size: 46px; font-weight: bold; }
QLabel#duration { font-size: 24px; color: %(quiet)s; }
QLabel#box { background-color: #383838; border: 2px solid #6c8ebf; border-radius: 4px;
             font-size: 30px; padding: 24px 36px; }
QLabel#threshold { font-size: 26px; }
QLabel#hint { font-size: 26px; color: %(quiet)s; }
""" % {"bg": BACKGROUND, "fg": FOREGROUND, "quiet": QUIET}


def points_html(points):
    """Numerowana lista z wiszacym wcieciem jak w StressInduction (akapity, bo tabela w QLabel z zawijaniem
    zle liczy wysokosc i ucina kolejne punkty)."""
    return "".join("<p style='margin-left:50px; text-indent:-50px; margin-bottom:14px'>%d.&nbsp;&nbsp;&nbsp;%s</p>"
                   % (number, html.escape(text)) for number, text in enumerate(points, start=1))


class SessionWindow(QWidget):
    finished = QtCore.pyqtSignal(str, bool)   # (czesc badania, czy przerwane)

    def __init__(self):
        super(SessionWindow, self).__init__()
        self.setObjectName("session")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)
        self.setWindowTitle("ANSight - badanie")
        self.setCursor(QtCore.Qt.BlankCursor)

        layout = QVBoxLayout()
        layout.setSpacing(18)
        layout.setContentsMargins(60, 40, 60, 40)
        self.setLayout(layout)
        layout.addStretch(1)

        self.header_label = QLabel("")
        self.header_label.setObjectName("header")
        self.title_label = QLabel("")
        self.title_label.setObjectName("title")
        self.duration_label = QLabel("")
        self.duration_label.setObjectName("duration")
        for label in (self.header_label, self.title_label, self.duration_label):
            label.setAlignment(QtCore.Qt.AlignCenter)
            layout.addWidget(label)

        # ramka z instrukcja = jedna etykieta z obramowaniem (szerokosc ustawiana w show_screen),
        # dzieki temu wysokosc przy zawijaniu tekstu liczy sie poprawnie
        self.points_label = QLabel("")
        self.points_label.setObjectName("box")
        self.points_label.setWordWrap(True)
        self.points_label.setTextFormat(QtCore.Qt.RichText)
        self.box = self.points_label
        layout.addWidget(self.points_label, 0, QtCore.Qt.AlignHCenter)

        self.threshold_label = QLabel("")
        self.threshold_label.setObjectName("threshold")
        self.threshold_label.setTextFormat(QtCore.Qt.RichText)
        self.hint_label = QLabel("")
        self.hint_label.setObjectName("hint")
        for label in (self.threshold_label, self.hint_label):
            label.setAlignment(QtCore.Qt.AlignCenter)
            layout.addWidget(label)
        layout.addStretch(1)

        # okna zadan: wspolne (relaks, N-back, Stroop, ...) i osobne dla kwadratow oraz tekstu z reklamami
        self.builtin = BuiltinTaskWidget()
        self.squares = SquaresTaskWidget()
        self.reading = ReadingTaskWidget()
        self.task_widgets = {builtin_tasks.SQUARES: self.squares, builtin_tasks.READING: self.reading}
        for widget in (self.builtin, self.squares, self.reading):
            widget.task_ended.connect(self.item_ended)
        self.video = VideoWidget()
        self.video.task_ended.connect(self.item_ended)
        self.video.hide()
        layout.addWidget(self.video)

        self.part = ""
        self.stages = []
        self.folder = ""
        self.code = ""
        self.stage_idx = 0
        self.item_idx = 0
        self.state = "idle"
        self.esc_armed = False
        self.stage_start = 0
        self.stage_scores = []
        self.stage_aborted = False
        self.stage_note = ""
        self.results = []

    # ---------- start / koniec ----------

    def run(self, part, stages, folder, code):
        self.part = part
        self.stages = stages
        self.folder = folder
        self.code = code
        self.stage_idx = 0
        self.results = []
        self.showFullScreen()
        self.show_intro()

    def close_session(self, aborted):
        for widget in (self.builtin, self.squares, self.reading):
            widget.stop()
        self.video.stop()
        self.video.hide()
        self.state = "idle"
        self.hide()
        self.finished.emit(self.part, aborted)

    # ---------- ekrany ----------

    def show_screen(self, header, title, duration, body_html, threshold_html, hint):
        self.header_label.setText(header)
        self.title_label.setText(title)
        self.duration_label.setText(duration)
        width = max(800, min(1500, int(self.width() * 0.75)))
        self.points_label.setFixedWidth(width)
        self.points_label.setText(body_html)
        # QLabel z akapitami i zawijaniem zaniza wysokosc - zapas na jedna linie
        self.points_label.setMinimumHeight(self.points_label.heightForWidth(width) + 45)
        self.box.setVisible(bool(body_html))
        self.threshold_label.setText(threshold_html)
        self.threshold_label.setVisible(bool(threshold_html))
        self.hint_label.setText(hint)
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def show_intro(self):
        stage = self.stages[self.stage_idx]
        threshold = stage.get("threshold")
        threshold_html = ("Minimalny wynik gwarantujący zaliczenie etapu: <b style='color:%s'>%d%%</b>"
                          % (BAD, threshold)) if threshold else ""
        self.state = "intro"
        self.esc_armed = False
        self.show_screen("Etap %d z %d" % (self.stage_idx + 1, len(self.stages)),
                         stage["title"],
                         "(%s)" % study.duration_text(study.stage_duration_ms(stage)),
                         points_html(stage["points"]),
                         threshold_html,
                         "Naciśnij SPACJĘ, aby rozpocząć etap.")

    def show_summary(self):
        scored = [r for r in self.results if r["threshold"]]
        if not scored:
            self.show_debrief()
            return
        rows = []
        for r in scored:
            score = r["score"]
            ok = score is not None and score >= r["threshold"]
            value = "%d%%" % round(score) if score is not None else "brak"
            rows.append("<tr><td style='padding:8px 40px 8px 0'>Etap %d: %s</td>"
                        "<td style='padding:8px 24px; color:%s; font-weight:bold'>%s</td>"
                        "<td style='padding:8px 0; color:%s'>(minimum %d%%)</td></tr>"
                        % (r["stage"], html.escape(r["title"]), GOOD if ok else BAD, value, QUIET, r["threshold"]))
        self.state = "summary"
        self.show_screen("", "Wyniki", "Wyniki procentowe osiągnięte na punktowanych etapach",
                         "<table>%s</table>" % "".join(rows), "", "Naciśnij SPACJĘ, aby przejść dalej.")

    def show_debrief(self):
        self.state = "end"
        self.show_screen("", "", "", html.escape(study.DEBRIEF_TEXT).replace("\n", "<br>"), "",
                         "(prowadzący: Esc – powrót do ekranu startowego)")

    def show_calibration_end(self):
        self.state = "end"
        self.show_screen("", "", "", html.escape(study.CALIBRATION_END_TEXT).replace("\n", "<br>"), "",
                         "(prowadzący: Esc – powrót do ekranu startowego)")

    # ---------- etapy ----------

    def start_stage(self):
        self.state = "running"
        self.item_idx = 0
        self.stage_start = int(time.time() * 1000)
        self.stage_scores = []
        self.stage_aborted = False
        self.stage_note = ""
        self.run_item()

    def run_item(self):
        stage = self.stages[self.stage_idx]
        item = stage["items"][self.item_idx]
        task = study.item_task(item, self.item_idx + 1)
        context = {
            "user_id": self.code,
            "task_no": "%d.%d" % (self.stage_idx + 1, self.item_idx + 1),
            "trials_csv": os.path.join(self.folder, "trials.csv"),
            "skip_instruction": True,
            "part": self.part,
            "stage": self.stage_idx + 1,
            "stage_count": len(self.stages),
            "stage_name": stage["title"],
            "label": stage["label"],
        }
        if isinstance(item, dict):
            if os.path.exists(item["video"]):
                self.video.show()
                self.video.start(task, context)
                return
            # brak filmu (np. testowanie bez plikow): kropka na ekranie przez ten sam czas
            print("warning: missing video", item["video"], "- showing a dot instead")
            self.stage_note += "brak pliku %s; " % item["video"]
            task = [task[0], task[1] + " (brak filmu)", "relax",
                    builtin_tasks.make_path(builtin_tasks.REST, {"display": "dot"}), "00:00:00", task[5]]
        kind = builtin_tasks.parse_path(task[3])[0]
        self.task_widgets.get(kind, self.builtin).start(task, context)

    def item_ended(self, summary):
        sender = self.sender()
        if sender is self.video:
            self.video.hide()
        elif getattr(sender, "last_score", None) is not None:
            self.stage_scores.append(sender.last_score)
        if summary and str(summary[0]).startswith("aborted"):
            self.stage_aborted = True
        # kolejny krok po powrocie z sygnalu (bez zagniezdzania startu zadania w jego zakonczeniu)
        QtCore.QTimer.singleShot(0, self.next_item)

    def next_item(self):
        if self.state != "running":
            return
        self.item_idx += 1
        if self.item_idx < len(self.stages[self.stage_idx]["items"]):
            self.run_item()
        else:
            self.end_stage()

    def end_stage(self):
        stage = self.stages[self.stage_idx]
        end = int(time.time() * 1000)
        score = sum(self.stage_scores) / len(self.stage_scores) if self.stage_scores else None
        results.append_stage(self.folder, {
            "part": self.part, "stage": self.stage_idx + 1, "stage_name": stage["title"], "label": stage["label"],
            "start_epoch_ms": self.stage_start, "end_epoch_ms": end,
            "start_time": results.time_text(self.stage_start), "end_time": results.time_text(end),
            "score_pct": "%.1f" % score if score is not None else "", "threshold_pct": stage.get("threshold", ""),
            "aborted": self.stage_aborted, "note": self.stage_note.strip(),
        })
        self.results.append({"stage": self.stage_idx + 1, "title": stage["title"], "score": score,
                             "threshold": stage.get("threshold")})
        self.stage_idx += 1
        if self.stage_idx < len(self.stages):
            self.show_intro()
        elif self.part == study.MAIN_TEST_NAME:
            self.show_summary()
        else:
            self.show_calibration_end()

    # ---------- klawiatura ----------

    def keyPressEvent(self, event):
        key = event.key()
        if self.state == "intro":
            if key == QtCore.Qt.Key_Space:
                self.start_stage()
            elif key == QtCore.Qt.Key_Escape:
                if self.esc_armed:
                    self.close_session(True)
                else:
                    self.esc_armed = True
                    self.hint_label.setText("Naciśnij Esc jeszcze raz, aby PRZERWAĆ badanie  (SPACJA – kontynuuj)")
        elif self.state == "summary" and key == QtCore.Qt.Key_Space:
            self.show_debrief()
        elif self.state == "end" and key == QtCore.Qt.Key_Escape:
            self.close_session(False)
