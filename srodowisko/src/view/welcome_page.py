"""Ekran startowy: ankieta osoby badanej (jak w StressInduction) i dwa przyciski - Kalibracja i Test glowny.

Przebieg obu czesci jest zapisany w kodzie (src/model/study.py). Wyniki trafiaja do folderu osoby
resources/wyniki/<kod>_<data>_<godzina>/ - kalibracja i test tej samej osoby do tego samego folderu.
"""
from PyQt5 import QtCore
from PyQt5.QtWidgets import QWidget, QPushButton, QLabel, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, \
    QSpinBox, QRadioButton, QButtonGroup, QMessageBox

from src.model import results, study

PART_NAMES = {study.CALIBRATION_NAME: "Kalibracja", study.MAIN_TEST_NAME: "Test główny"}

STYLE = """
QWidget#start { background-color: #323232; }
QLabel, QRadioButton { color: #e6e6e6; font-family: Arial; font-size: 24px; background: transparent; }
QLabel#title { font-size: 44px; font-weight: bold; }
QLabel#subtitle { font-size: 26px; color: #b0b0b0; }
QLabel#note { font-size: 20px; color: #b0b0b0; }
QLabel#status { font-size: 20px; color: #b0b0b0; }
QLineEdit, QSpinBox { font-family: Arial; font-size: 24px; padding: 6px 10px; min-width: 220px;
                      background: #e6e6e6; color: #202020; border: 1px solid #6c8ebf; }
QPushButton#part_btn { font-family: Arial; font-size: 30px; font-weight: bold; padding: 22px 30px; min-width: 300px;
                       background: #e6e6e6; color: #202020; border: 2px solid #6c8ebf; border-radius: 6px; }
QPushButton#part_btn:hover { background: #ffffff; }
QPushButton#part_btn:disabled { background: #707070; color: #a0a0a0; }
"""


def radio_group(parent, names):
    group = QButtonGroup(parent)
    row = QHBoxLayout()
    for i, name in enumerate(names):
        button = QRadioButton(name)
        group.addButton(button, i)
        row.addWidget(button)
    row.addStretch()
    layout_widget = QWidget()
    layout_widget.setLayout(row)
    return group, layout_widget


class WelcomePage(QWidget):
    start_part = QtCore.pyqtSignal(str, str, str)   # (czesc badania, folder wynikow, kod osoby)

    def __init__(self):
        super(WelcomePage, self).__init__()
        self.setObjectName("start")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        self.session_code = ""
        self.session_folder = ""
        self.done = {}

        layout = QVBoxLayout()
        layout.setAlignment(QtCore.Qt.AlignCenter)
        layout.setSpacing(20)
        self.setLayout(layout)

        title = QLabel("Witamy w badaniu ANSight")
        title.setObjectName("title")
        subtitle = QLabel("Wprowadź dane osoby badanej:")
        subtitle.setObjectName("subtitle")
        for label in (title, subtitle):
            label.setAlignment(QtCore.Qt.AlignCenter)
            layout.addWidget(label)

        form = QFormLayout()
        form.setHorizontalSpacing(30)
        form.setVerticalSpacing(16)
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("np. P01")
        form.addRow("Identyfikator:", self.code_edit)
        self.sex_group, sex_row = radio_group(self, ["Kobieta", "Mężczyzna", "Inna / wolę nie podawać"])
        form.addRow("Płeć:", sex_row)
        self.age_edit = QSpinBox()
        self.age_edit.setRange(16, 99)
        self.age_edit.setValue(25)
        form.addRow("Wiek:", self.age_edit)
        self.hand_group, hand_row = radio_group(self, ["Prawa", "Lewa", "Obie"])
        form.addRow("Dominująca ręka:", hand_row)
        form_widget = QWidget()
        form_widget.setLayout(form)
        layout.addWidget(form_widget, 0, QtCore.Qt.AlignHCenter)

        note = QLabel("Wpisujemy kod osoby (P01, P02…), nigdy imienia i nazwiska.")
        note.setObjectName("note")
        note.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.setSpacing(60)
        buttons.setAlignment(QtCore.Qt.AlignCenter)
        self.calibration_btn = QPushButton(PART_NAMES[study.CALIBRATION_NAME])
        self.calibration_btn.clicked.connect(lambda: self.request_start(study.CALIBRATION_NAME))
        self.test_btn = QPushButton(PART_NAMES[study.MAIN_TEST_NAME])
        self.test_btn.clicked.connect(lambda: self.request_start(study.MAIN_TEST_NAME))
        for button in (self.calibration_btn, self.test_btn):
            button.setObjectName("part_btn")
            button.setMinimumWidth(400)
            button.setCursor(QtCore.Qt.PointingHandCursor)
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status")
        self.status_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.status_label)

    def survey(self):
        sex = self.sex_group.checkedButton()
        hand = self.hand_group.checkedButton()
        return {"sex": sex.text() if sex else "", "age": self.age_edit.value(), "hand": hand.text() if hand else ""}

    def request_start(self, part):
        code = results.clean_code(self.code_edit.text())
        if not code:
            QMessageBox.warning(self, "Brak kodu", "Wpisz identyfikator osoby (np. P01).")
            return
        if code != self.session_code:
            # nowa osoba -> nowy folder wynikow z ankieta
            self.session_code = code
            self.session_folder = results.create_session_folder(code, self.survey())
            self.done = {}
        elif part in self.done:
            answer = QMessageBox.question(
                self, "Powtórzyć?", "%s dla osoby %s była już uruchomiona. Uruchomić ponownie?"
                % (PART_NAMES[part], code))
            if answer != QMessageBox.Yes:
                return
        self.start_part.emit(part, self.session_folder, code)

    def mark_done(self, part, aborted):
        self.done[part] = "przerwana" if aborted else "wykonana"
        parts = ", ".join("%s: %s" % (PART_NAMES[p], state) for p, state in self.done.items())
        self.status_label.setText("Osoba %s  |  %s  |  wyniki: %s" % (self.session_code, parts, self.session_folder))
