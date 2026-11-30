import copy
import os

from PyQt5 import QtCore
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QRadioButton, QPushButton, QHBoxLayout


class TestWidget(QWidget):
    task_ended = QtCore.pyqtSignal(list)

    def __init__(self):
        super(TestWidget, self).__init__()

        self.file_path = None
        self.test_data = ""
        self.characters = ["a", "b", "c", "d"]
        self.question_list = []
        self.correct_answers = []
        self.user_answers = []
        self.answer_list = []
        self.question_idx = 0
        self.answer_selection_btn_list = []

        layout = QVBoxLayout()
        self.setLayout(layout)
        layout.setAlignment(QtCore.Qt.AlignCenter)

        self.task_data = []

        # limit czasu na caly test; domyslnie 1:30, mozna zmienic w Settings (kolumna konca przy pliku .txt)
        self.default_limit_ms = 90 * 1000
        self.limit_ms = self.default_limit_ms
        self.elapsed = QtCore.QElapsedTimer()
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.timing)
        self.timer_label = QLabel("")
        self.timer_label.setAlignment(QtCore.Qt.AlignHCenter)
        self.timer_label.setObjectName("timer")
        layout.addWidget(self.timer_label)

        self.question_label = QLabel(None)
        self.question_label.setObjectName("test_data")
        layout.addWidget(self.question_label)

        self.image_label = QLabel(self)
        self.pixmap = QPixmap(None)
        self.image_label.setPixmap(self.pixmap)
        self.image_label.resize(300, 300) # self.pixmap.width(), self.pixmap.height())
        self.image_label.setAlignment(QtCore.Qt.AlignHCenter)
        layout.addWidget(self.image_label)

        for idx_characters in range(len(self.characters)):
            self.answer_selection_btn_list.append(QRadioButton("None"))
            self.answer_selection_btn_list[idx_characters].character = self.characters[idx_characters]
            self.answer_selection_btn_list[idx_characters].toggled.connect(self.answer_selection)
            layout.addWidget(self.answer_selection_btn_list[idx_characters])

        self.answer_selection_btn_0 = QRadioButton("None")
        layout.addWidget(self.answer_selection_btn_0)
        self.answer_selection_btn_0.hide()

        move_btn_layout = QHBoxLayout()
        move_btn_layout.setAlignment(QtCore.Qt.AlignCenter)
        layout.addLayout(move_btn_layout)

        move_on_btn = QPushButton("Next")
        move_on_btn.clicked.connect(self.move_on)
        move_on_btn.setObjectName("welcome_btn")
        move_btn_layout.addWidget(move_on_btn)

    def reset(self):
        self.question_idx = 0
        self.timer.stop()

    def answer_selection(self):
        answer_selection_btn = self.sender()
        if answer_selection_btn.isChecked():
            self.user_answers[self.question_idx - 1] = answer_selection_btn.character

    def end(self):
        # zatrzymaj odliczanie - inaczej po wczesniejszym zakonczeniu testu licznik dochodzil
        # do zera w trakcie kolejnego zadania i konczyl je przedwczesnie
        if not self.timer.isActive():
            return
        self.timer.stop()
        self.test_data.append(''.join(item for item in self.correct_answers))
        if self.user_answers:
            self.test_data.append(''.join(item for item in self.user_answers))
        else:
            self.test_data.append("empty")
        self.task_ended.emit(self.test_data)

    def move_on(self):
        if self.question_idx == len(self.answer_list):
            self.end()
        else:
            self.question_label.setText(self.question_list[self.question_idx])
            try:
                filename, file_extension = os.path.splitext(self.file_path)
                self.pixmap = QPixmap(filename + str(self.question_idx + 1)+".jpg")
                self.image_label.setPixmap(self.pixmap)
                self.image_label.show()
            except:
                self.image_label.hide()
            for idx_characters in range(len(self.characters)):
                self.answer_selection_btn_list[idx_characters]\
                    .setText(self.answer_list[self.question_idx][idx_characters])
            self.answer_selection_btn_0.setChecked(True)
            self.question_idx += 1

    def get_question(self):
        answer_list = []
        with open(self.file_path, "r", encoding="utf8") as reader:
            for line in reader:
                if line[0].isdigit():
                    self.question_list.append(line.strip())
                elif line[0] == "P":
                    self.correct_answers.append(line[20])
                    self.answer_list.append(answer_list)
                    answer_list = []
                elif line[0].isalpha():
                    answer_list.append(line.strip())
        # "-" = brak odpowiedzi; dzieki temu pozycje w CSV zgadzaja sie z numerami pytan
        self.user_answers = ['-' for i in range(len(self.correct_answers))]

    @staticmethod
    def parse_limit_ms(text):
        """'HH:MM:SS' -> milisekundy; None dla pustego lub zerowego limitu."""
        try:
            h, m, s = (int(x) for x in text.split(":"))
        except (AttributeError, ValueError):
            return None
        ms = ((h * 60 + m) * 60 + s) * 1000
        return ms or None

    def show_remaining(self, ms):
        seconds = max(0, (ms + 999) // 1000)
        self.timer_label.setText("{:02d}:{:02d}:{:02d}".format(seconds // 3600, seconds // 60 % 60, seconds % 60))

    def start(self, task):
        # limit czasu testu = kolumna end_time (task[5]), ustawiana w Settings; brak -> domyslne 1:30
        self.limit_ms = self.parse_limit_ms(task[5]) or self.default_limit_ms
        self.elapsed.start()
        self.show_remaining(self.limit_ms)

        self.timer.start(200)
        self.question_idx = 0
        self.question_list = []
        self.correct_answers = []
        self.answer_list = []
        self.test_data = []
        self.file_path = task[3]
        self.get_question()
        self.move_on()

    def timing(self):
        remaining = self.limit_ms - self.elapsed.elapsed()
        self.show_remaining(remaining)
        if remaining <= 0:
            self.end()
