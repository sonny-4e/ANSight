from PyQt5 import QtCore
from PyQt5.QtCore import QUrl
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtMultimediaWidgets import QVideoWidget
from PyQt5.QtWidgets import QWidget, QVBoxLayout


class VideoWidget(QWidget):
    task_ended = QtCore.pyqtSignal(list)

    def __init__(self):
        super(VideoWidget, self).__init__()

        self.video_data = []
        # True tylko gdy trwa odtwarzanie zadania - chroni przed podwojnym zakonczeniem
        # i przed przejsciem do kolejnego zadania przy recznym stop() (Reset / Back to menu)
        self.active = False

        layout = QVBoxLayout()
        self.setLayout(layout)

        self.video_widget = QVideoWidget()
        self.video_widget.setMaximumSize(800, 600)
        layout.addWidget(self.video_widget)

        # Bez flagi VideoSurface - z nia backend Media Foundation nie odtwarza MP4
        self.media_player = QMediaPlayer(None)
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.mediaStatusChanged.connect(self.media_status_changed)
        self.media_player.error.connect(self.media_error)

    def media_status_changed(self, status):
        if status == QMediaPlayer.EndOfMedia:
            self.finish("empty")

    def media_error(self, error):
        print("error: cannot play the video:", error, self.media_player.errorString())
        self.finish("error")

    def finish(self, result):
        if not self.active:
            return
        self.active = False
        self.video_widget.setFullScreen(False)
        self.video_data = [result, result]
        self.task_ended.emit(self.video_data)

    def start(self, task):
        self.video_data = []
        self.active = True
        self.media_player.setMedia(QMediaContent(QUrl.fromLocalFile(task[3])))
        self.video_widget.setFullScreen(True)
        self.media_player.play()

    def stop(self):
        self.active = False
        self.media_player.stop()
        self.video_widget.setFullScreen(False)
