import csv
import os
import random
import time
from datetime import datetime

from PyQt5 import QtCore, QtMultimedia
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QPixmap
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtMultimediaWidgets import QVideoWidget
from PyQt5.QtWidgets import QVBoxLayout, QWidget, QHBoxLayout, QPushButton, QLabel, QMessageBox, QLineEdit, QTextEdit
from win32api import GetSystemMetrics


class CalibrationWindow(QWidget):
    btn_clicked_signal = QtCore.pyqtSignal(bool)

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Calibration")
        self.setFixedSize(GetSystemMetrics(0), GetSystemMetrics(1)-100)

        layout = QVBoxLayout()
        self.setLayout(layout)

        self.video_widget = QVideoWidget()
        layout.addWidget(self.video_widget)
        # self.video_widget.setMaximumSize(800, 600)
        # Bez flagi VideoSurface - z nia backend Media Foundation nie odtwarza MP4
        self.media_player = QMediaPlayer(None)
        self.media_player.setVideoOutput(self.video_widget)
        # koniec filmu = EndOfMedia (a nie StoppedState, ktory pojawia sie tez przy recznym stop() w reset())
        self.media_player.mediaStatusChanged.connect(self.media_status_changed)
        self.media_player.error.connect(self.media_error)

        self.question_label = QLabel("None")
        layout.addWidget(self.question_label)
        font = "font-size: 30px;"
        self.question_label.setStyleSheet(font)
        self.question_label.setAlignment(QtCore.Qt.AlignCenter)
        self.question_label.hide()

        self.stroop_test_widget = QWidget()
        self.stroop_test_layout = QHBoxLayout()
        self.stroop_test_widget.setLayout(self.stroop_test_layout)
        layout.addWidget(self.stroop_test_widget)
        self.stroop_test_widget.hide()

        self.left_choice_btn = QPushButton("None")
        self.left_choice_btn.index = 0
        self.left_choice_btn.clicked.connect(self.choice_made)
        self.stroop_test_layout.addWidget(self.left_choice_btn)

        self.right_choice_btn = QPushButton("None")
        self.right_choice_btn.index = 0
        self.right_choice_btn.clicked.connect(self.choice_made)
        self.stroop_test_layout.addWidget(self.right_choice_btn)

        self.time = 0
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.timing)
        # czas na odpowiedz w tescie Stroopa (ms), liczony od nowa dla kazdego pytania
        self.question_time_ms = 2500
        self.question_timer = QtCore.QTimer()
        self.question_timer.setSingleShot(True)
        self.question_timer.timeout.connect(self.question_timeout)
        self.event_id = 1000
        self.time_start = 0
        self.time_stop = 0

        self.play_sound = "resources/calibration_resources/error_sound.wav"
        # self.play_alarm = "resources/calibration_resources/alarm_2.wav"

        self.wrong_answers_counter = 0
        self.colors = ["black", "cyan", "blue", "gold", "pink", "yellow", "khaki", "green", "gray", "lavender", "lime"]

        self.calibration_ended_label = QLabel("The calibration is complete.")
        layout.addWidget(self.calibration_ended_label)
        self.calibration_ended_label.setStyleSheet(font)
        self.calibration_ended_label.setAlignment(QtCore.Qt.AlignCenter)
        self.calibration_ended_label.hide()

        self.instruction_widget = QWidget()
        self.instruction_widget_layout = QVBoxLayout()
        self.instruction_widget.setLayout(self.instruction_widget_layout)
        layout.addWidget(self.instruction_widget)
        self.instruction_widget.hide()

        self.instruction_label = QLabel(self)
        self.instruction_label.setAlignment(QtCore.Qt.AlignCenter)
        self.pixmap = QPixmap("resources/calibration_resources/instrukcja_size1.jpg")
        self.instruction_label.setPixmap(self.pixmap)
        self.instruction_label.resize(150, 150)
        self.instruction_widget_layout.addWidget(self.instruction_label)

        self.skip_instruction_btn = QPushButton("Ok, skip ;)")
        self.skip_btn_box = QVBoxLayout()
        self.skip_btn_box.setAlignment(QtCore.Qt.AlignCenter)
        self.skip_btn_box.addWidget(self.skip_instruction_btn)
        self.skip_instruction_btn.clicked.connect(self.instruction_is_skipped)
        self.instruction_widget_layout.addLayout(self.skip_btn_box)

        self.csv_headers = ["id", "system time", "user", "gender", "age", "additional information", "file name",
                            "stimuli type", "user answer"]

        self.blinking = False
        self.blinking_count = 0

    def start(self):
        self.relax_event()
        #self.stress_event()

    def relax_event(self):
        self.event_id += 1
        content = [self.event_id, str(datetime.now())[:-3], "empty", "empty",
                                  "empty", "empty", "pieski_do_kalibracji", "relax", "empty", "empty", "empty", "empty"]
        self.write_to_csv(content)
        self.video_widget.setFullScreen(True)
        self.video_widget.show()
        self.media_player.setMedia(QMediaContent(QUrl.fromLocalFile(os.path.abspath("resources/calibration_resources/pieski_do_kalibracji.mp4"))))
        self.media_player.play()

    def media_status_changed(self, status):
        if status == QMediaPlayer.EndOfMedia:
            self.video_ended()

    def media_error(self, error):
        print("error: cannot play the calibration video:", error, self.media_player.errorString())
        self.video_ended()

    def video_ended(self):
        self.video_widget.hide()
        self.video_widget.setFullScreen(False)
        if self.event_id < 1002:
            self.stress_event()
        else:
            self.calibration_ended_label.show()

    def stress_event(self):
        self.video_widget.hide()
        self.event_id += 1
        content = [self.event_id, str(datetime.now())[:-3], "empty", "empty",
                                  "empty", "empty", "test_stroopa", "stress", "empty", "empty", "empty", "empty"]
        self.write_to_csv(content)
        self.time_start = [datetime.now().strftime("%Y%m%d%H%M%S%f")[:-3]]
        self.time_stop = 0
        self.question_label.show()
        self.stroop_test_widget.show()
        self.stroop_test()
        self.timer.start(1000)

    def instruction_event(self):

        self.event_id += 1
        content = [self.event_id, str(datetime.now())[:-3], "empty", "empty",
                   "empty", "empty", "instrukcja", "relax", "empty", "empty", "empty", "empty"]
        self.write_to_csv(content)
        self.instruction_widget.show()

    def instruction_is_skipped(self):
        self.instruction_widget.hide()
        self.relax_event()

    def closeEvent(self, event):
        reply = QMessageBox.question(self, 'Window Close', 'Are you sure you want to close the window?',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.reset(True)
            # self.get_time("kalibracja_zakonczona", -1)
            event.accept()
        else:
            event.ignore()

    def timing(self):
        self.time += 1
        if self.time >= 120 or self.wrong_answers_counter >= 5:
            self.timer.stop()
            self.question_timer.stop()
            self.question_label.hide()
            self.stroop_test_widget.hide()
            self.instruction_event()
            self.blinking = False
            self.setStyleSheet('')

        if self.blinking:
            self.blinking_count += 1
            if self.blinking_count % 2 == 0:
                self.setStyleSheet('background-color: green')
            else:
                self.setStyleSheet('background-color: yellow')
            if self.blinking_count >= 3:
                self.blinking = False
                self.blinking_count = 0
                self.setStyleSheet('')

    def write_to_csv(self, content):
        with open("resources/measurements.csv", "a", newline="") as csvfile:
            writer = csv.writer(csvfile, quoting=csv.QUOTE_NONE, escapechar='\\')
            writer.writerow(content)

    def choice_made(self):
        button = self.sender()
        if button.index == 0:
            QtMultimedia.QSound.play(self.play_sound)
            self.setStyleSheet('background-color: yellow')
            self.blinking = True
            self.blinking_count = 1
            self.wrong_answers_counter += 1
        self.event_id += 1
        content = [self.event_id, str(datetime.now())[:-3], "empty", "empty", "empty",
                   "empty", "test_stroopa", "stress", "empty", "empty", "empty", button.index]
        self.write_to_csv(content)
        self.stroop_test()

    def question_timeout(self):
        # brak odpowiedzi w czasie - zapis do CSV jako "timeout" i nowe pytanie
        QtMultimedia.QSound.play(self.play_sound)
        self.event_id += 1
        content = [self.event_id, str(datetime.now())[:-3], "empty", "empty", "empty",
                   "empty", "test_stroopa", "stress", "empty", "empty", "empty", "timeout"]
        self.write_to_csv(content)
        self.stroop_test()

    @staticmethod
    def button_style(ink):
        return "border-radius: 20px; background-color: white; font-size: 30px; " \
               "width: 150px; height: 50px; color: " + ink + ";"

    def stroop_test(self):
        # poprawny przycisk: slowo = kolor docelowy, napisane innym kolorem
        # bledny przycisk: inne slowo, napisane kolorem docelowym (pulapka Stroopa)
        color = random.choice(self.colors)
        others = [c for c in self.colors if c != color]
        correct_ink, wrong_word = random.sample(others, 2)
        self.question_label.setText("Please choose " + color + " color.")

        if random.choice([True, False]):
            correct_btn, wrong_btn = self.left_choice_btn, self.right_choice_btn
        else:
            correct_btn, wrong_btn = self.right_choice_btn, self.left_choice_btn

        correct_btn.index = 1
        correct_btn.setText(color)
        correct_btn.setStyleSheet(self.button_style(correct_ink))

        wrong_btn.index = 0
        wrong_btn.setText(wrong_word)
        wrong_btn.setStyleSheet(self.button_style(color))

        self.question_timer.start(self.question_time_ms)

    def reset(self, state):
        self.timer.stop()
        self.question_timer.stop()
        self.time = 0
        self.blinking = False
        self.blinking_count = 0
        self.setStyleSheet('')
        self.wrong_answers_counter = 0
        self.video_widget.hide()
        if self.media_player.state() == QMediaPlayer.PlayingState:
            self.media_player.stop()
        self.question_label.hide()
        self.stroop_test_widget.hide()
        self.instruction_widget.hide()
        self.event_id = 1000
        if state:
            self.calibration_ended_label.hide()