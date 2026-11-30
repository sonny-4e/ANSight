import configparser

from pymediainfo import MediaInfo
from PyQt5 import QtCore
from PyQt5.QtCore import QFileInfo, QTime
from PyQt5.QtWidgets import QWidget, QPushButton, QGridLayout, QHBoxLayout, QVBoxLayout, QLabel, QLineEdit, \
    QCheckBox, QFileDialog, QScrollArea, QTimeEdit

from src.model import builtin_tasks
from src.view.settings_page_components import builtin_stage_dialog


class StimuliListViewWidget(QWidget):
    view_task = QtCore.pyqtSignal(list, int, str)
    get_tasks_signal = QtCore.pyqtSignal(str)
    add_task_signal = QtCore.pyqtSignal(list)
    include_task_signal = QtCore.pyqtSignal(int)
    exclude_task_signal = QtCore.pyqtSignal(int)
    delete_all_tasks_signal = QtCore.pyqtSignal(str)
    delete_task_signal = QtCore.pyqtSignal(int)
    update_task_end_time_signal = QtCore.pyqtSignal(int, str)

    default_test_limit = '00:01:30'

    def __init__(self):
        super(StimuliListViewWidget, self).__init__()

        self.stimuli_task_list = []
        self.checked_tasks_id = []
        layout = QGridLayout()
        self.setLayout(layout)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_content = QWidget(self.scroll_area)
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_content.setLayout(self.scroll_layout)
        self.scroll_area.setWidget(self.scroll_content)
        layout.addWidget(self.scroll_area, 1, 1, 1, -1)

        self.stimuli_type = ""
        self.file_number = 0
        self.no_file_path_label = QLabel("No file added.")
        self.no_file_path_label.setObjectName("no_file_path_label")
        self.no_file_path_label.setAlignment(QtCore.Qt.AlignCenter)
        self.scroll_layout.addWidget(self.no_file_path_label)

        self.add_file_btn = QPushButton("Add file")
        self.add_file_btn.clicked.connect(self.add_new_task)
        layout.addWidget(self.add_file_btn, 2, 1)

        self.save_user_settings_btn = QPushButton("Clear all")
        self.save_user_settings_btn.clicked.connect(self.clear_file_path_list)
        layout.addWidget(self.save_user_settings_btn, 2, 3)

        # etapy wbudowane (relaks / N-back / podazanie wzrokiem / PASAT) - kreator z wariantami
        self.add_builtin_btn = QPushButton("Add built-in stage...")
        self.add_builtin_btn.clicked.connect(self.add_builtin_task)
        layout.addWidget(self.add_builtin_btn, 3, 1, 1, 3)

    def add_builtin_task(self):
        dialog = builtin_stage_dialog.BuiltinStageDialog(self)
        if dialog.exec():
            self.add_task_signal.emit(dialog.task_row())

    def load_all_tasks(self):
        self.get_tasks_signal.emit(self.stimuli_type)
        self.file_number = 0

    def update_task_list(self, task_list):
        self.stimuli_task_list = task_list
        self.update_task_widgets()

    def update_task_widgets(self):
        self.clear_all()
        if self.stimuli_task_list:
            self.add_task_widgets(self.stimuli_task_list)
            self.no_file_path_label.hide()
        else:
            self.no_file_path_label.show()

    def add_new_task(self):
        dialog = QFileDialog()
        dialog.setFileMode(QFileDialog.ExistingFiles)
        if dialog.exec():
            file_paths = dialog.selectedFiles()
            for file_path in file_paths:
                file = QFileInfo(file_path)
                new_task = [file.baseName(), self.stimuli_type, file.filePath(), '00:00:00', '00:00:00']
                self.file_number += 1
                self.add_task_signal.emit(new_task)
                # new_task_with_id = [-1] + new_task
                # self.add_task_widgets([new_task_with_id])

    _duration_cache = {}

    @classmethod
    def media_duration(cls, path):
        """Dlugosc pliku wideo/audio jako 'HH:MM:SS' albo None (np. plik .txt lub brak pliku)."""
        if path not in cls._duration_cache:
            result = None
            try:
                duration_ms = MediaInfo.parse(path).general_tracks[0].duration
                if duration_ms:
                    seconds = round(float(duration_ms) / 1000)
                    result = "{:02d}:{:02d}:{:02d}".format(seconds // 3600, seconds // 60 % 60, seconds % 60)
            except Exception as e:
                print("error: cannot read duration of", path, e)
            cls._duration_cache[path] = result
        return cls._duration_cache[path]

    def add_task_widgets(self, task_list):
        self.no_file_path_label.hide()
        for idx, item in enumerate(task_list):
            task_widget = QWidget()
            task_widget_layout = QHBoxLayout()
            task_widget.setLayout(task_widget_layout)

            add_task_box = QCheckBox(self)
            add_task_box.index = idx + 1

            if item[0] in self.checked_tasks_id:
                add_task_box.setChecked(True)
            add_task_box.stateChanged.connect(self.include_task)
            task_widget_layout.addWidget(add_task_box)

            file_name_line = QLineEdit(item[1])
            file_name_line.index = self.file_number
            #file_name_line.textEdited.connect(self.edit_task_name)
            task_widget_layout.addWidget(file_name_line)

            begin = QTimeEdit()
            begin.setDisplayFormat("HH:mm:ss")
            begin.setTime(QTime.fromString(item[3]))
            begin.index = idx + 1

            file = QFileInfo(item[2])
            # if file.suffix() == 'txt':
            #     begin.setReadOnly(True)
            begin.setReadOnly(True)
            begin.timeChanged.connect(self.task_time_begin)
            task_widget_layout.addWidget(begin)

            end = QTimeEdit()
            end.setDisplayFormat("HH:mm:ss")
            end.index = idx
            end_time = item[4]
            if builtin_tasks.is_builtin(item[2]):
                # przerwa / N-back / PASAT: to pole to czas trwania etapu
                end.default_value = '00:03:00'
                if end_time == '00:00:00':
                    end_time = end.default_value
                end.setTime(QTime.fromString(end_time))
                end.setToolTip("Duration of this stage (HH:MM:SS)")
                end.editingFinished.connect(self.task_time_end)
            elif file.suffix().lower() == 'txt':
                # test z pytaniami: to pole to limit czasu na caly test (puste/zero = domyslne 1:30)
                end.default_value = self.default_test_limit
                if end_time == '00:00:00':
                    end_time = self.default_test_limit
                end.setTime(QTime.fromString(end_time))
                end.setToolTip("Time limit for the whole test (HH:MM:SS)")
                end.editingFinished.connect(self.task_time_end)
            else:
                if end_time == '00:00:00':
                    # brak zapisanego konca - pokaz dlugosc filmu (tylko do wyswietlenia, nie zapisujemy do bazy)
                    end_time = self.media_duration(item[2]) or end_time
                end.setTime(QTime.fromString(end_time))
                end.setToolTip("Video length")
                end.setReadOnly(True)
            task_widget_layout.addWidget(end)

            view_task_btn = QPushButton("View")
            view_task_btn.index = self.file_number
            view_task_btn.setEnabled(False)
            view_task_btn.clicked.connect(self.switch_to_item_view)
            task_widget_layout.addWidget(view_task_btn)

            remove_task_btn = QPushButton("Remove")
            remove_task_btn.index = idx
            remove_task_btn.clicked.connect(self.remove_task)
            task_widget_layout.addWidget(remove_task_btn)

            self.scroll_layout.addWidget(task_widget)

    def update_configuration(self):
        pass

    def edit_task_name(self):
        line = self.sender()
        index = line.index
        self.stimuli_task_list[index - 1] = line.text()
        self.update_configuration()

    def task_time_begin(self):
        time = self.sender()
        index = time.index
        self.stimuli_tasks_time_start[index - 1] = time.text()
        self.update_configuration()

    def task_time_end(self):
        # zapis limitu czasu testu (.txt) do bazy
        time_edit = self.sender()
        task = self.stimuli_task_list[time_edit.index]
        value = time_edit.time().toString("HH:mm:ss")
        if value == '00:00:00':
            value = time_edit.default_value
            time_edit.setTime(QTime.fromString(value))
        if task[4] != value:
            task[4] = value
            self.update_task_end_time_signal.emit(task[0], value)

    def include_task(self, state):
        include_task_box = self.sender()
        index = include_task_box.index
        if state == QtCore.Qt.Checked:
            self.include_task_signal.emit(self.stimuli_task_list[index-1][0])
        else:
            self.exclude_task(self.stimuli_task_list[index-1][0])

    def exclude_task(self, task_id):
        self.exclude_task_signal.emit(task_id)

    def remove_task(self):
        btn = self.sender()
        index = btn.index
        self.delete_task_signal.emit(self.stimuli_task_list[index][0])
        self.load_all_tasks()

    def clear_file_path_list(self):
        for idx in range(len(self.stimuli_task_list)):
            self.exclude_task(idx)
        self.stimuli_task_list = []
        self.clear_all()
        self.file_number = 0
        self.no_file_path_label.show()
        self.delete_all_tasks_signal.emit(self.stimuli_type)

    def clear_all(self):
        for index in range(1, self.scroll_layout.count()):
            self.scroll_layout.itemAt(index).widget().deleteLater()

    def switch_to_item_view(self):
        btn = self.sender()
        index = btn.index
        # self.view_task.emit(self.stimuli_task_list, index - 1, self.stimuli_type)

    def check_added_tasks(self, checked_tasks_id):
        self.checked_tasks_id = checked_tasks_id

    def unchecked_all(self):
        for idx in range(1, self.scroll_layout.count()):
            widget = self.scroll_layout.itemAt(idx).widget()
            layout = widget.layout()
            child_widget = layout.itemAt(0).widget()
            # tylko wizualne odznaczenie przy zmianie konfiguracji - bez sygnalu, ktory usuwal
            # etapy z poprzedniej konfiguracji
            child_widget.blockSignals(True)
            child_widget.setCheckState(False)
            child_widget.blockSignals(False)
