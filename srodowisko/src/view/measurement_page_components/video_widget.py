import csv
import os
import time
from datetime import datetime

from PyQt5 import QtCore
from PyQt5.QtCore import QUrl
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtMultimediaWidgets import QVideoWidget
from PyQt5.QtWidgets import QWidget, QVBoxLayout

from src.model import builtin_tasks
from src.view.measurement_page_components.builtin_task_widget import TRIALS_CSV, TRIALS_HEADER, CONTEXT_FIELDS, \
    prepare_trials_file

class VideoWidget(QWidget):
    task_ended = QtCore.pyqtSignal(list)

    def __init__(self):
        super(VideoWidget, self).__init__()

        self.video_data = []
        self.active = False
        self.task = None
        self.context = {}
        self.duration_ms = 0
        self.clock = QtCore.QElapsedTimer()

        self.end_timer = QtCore.QTimer()
        self.end_timer.setSingleShot(True)
        self.end_timer.setTimerType(QtCore.Qt.PreciseTimer)
        self.end_timer.timeout.connect(lambda: self.finish("empty"))

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        self.setStyleSheet("background-color: black;")

        self.video_widget = QVideoWidget()
        self.video_widget.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.video_widget.installEventFilter(self)
        layout.addWidget(self.video_widget)

        self.media_player = QMediaPlayer(None)
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.mediaStatusChanged.connect(self.media_status_changed)
        self.media_player.error.connect(self.media_error)

    def eventFilter(self, obj, event):
        if obj is self.video_widget and event.type() == QtCore.QEvent.KeyPress:
            if event.key() == QtCore.Qt.Key_Escape and self.active:
                self.finish("aborted", aborted=True)
                return True
        return super(VideoWidget, self).eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape and self.active:
            self.finish("aborted", aborted=True)
        else:
            super(VideoWidget, self).keyPressEvent(event)

    def media_status_changed(self, status):
        if status == QMediaPlayer.EndOfMedia and self.active:
            if self.duration_ms > 0 and self.end_timer.isActive():
                self.media_player.setPosition(0)
                self.media_player.play()
            else:
                self.finish("empty")

    def media_error(self, error):
        print("error: cannot play the video:", error, self.media_player.errorString())
        self.finish("error")

    def finish(self, result, aborted=False):
        if not self.active:
            return
        self.active = False
        self.end_timer.stop()
        self.media_player.stop()
        self.log("task_abort" if aborted else "task_end", stimulus=result)
        self.video_widget.setFullScreen(False)
        self.video_data = [result, "empty" if aborted else result]
        self.task_ended.emit(self.video_data)

    def start(self, task, context=None):
        self.task = task
        self.context = context or {}
        self.duration_ms = builtin_tasks.duration_ms(task[5] if len(task) > 5 else "", 0)
        self.video_data = []
        self.active = True
        self.clock.start()
        self.log("task_start", expected=self.duration_ms, stimulus=task[3])
        if self.duration_ms > 0:
            self.end_timer.start(self.duration_ms)
        self.media_player.setMedia(QMediaContent(QUrl.fromLocalFile(os.path.abspath(task[3]))))
        if not self.context.get("embedded"):
            # osobne okno pelnoekranowe (stary tryb); w oknie sesji film jest pokazywany w nim samym
            # (embedded), bo osobne okno potrafilo otworzyc sie POD oknem sesji - film gral niewidoczny
            self.video_widget.setFullScreen(True)
        self.video_widget.setFocus()
        self.media_player.play()

    def stop(self):
        self.end_timer.stop()
        if self.active:
            self.log("task_abort")
        self.active = False
        self.media_player.stop()
        self.video_widget.setFullScreen(False)

    def log(self, event, **fields):
        epoch_ms = int(time.time() * 1000)
        row = {
            "user": self.context.get("user_id", ""),
            "task_no": self.context.get("task_no", ""),
            "task_name": self.task[1] if self.task else "",
            "kind": "video",
            "event": event,
            "epoch_ms": epoch_ms,
            "system_time": datetime.fromtimestamp(epoch_ms / 1000).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "t_ms": self.clock.elapsed() if self.clock.isValid() else "",
        }
        for key in CONTEXT_FIELDS:
            row[key] = self.context.get(key, "")
        row.update(fields)
        path = self.context.get("trials_csv", TRIALS_CSV)
        prepare_trials_file(path)
        with open(path, "a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=TRIALS_HEADER, extrasaction="ignore")
            if os.path.getsize(path) == 0:
                writer.writeheader()
            writer.writerow(row)