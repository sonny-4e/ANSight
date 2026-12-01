"""Kreator etapu wbudowanego: wybor rodzaju, gotowego wariantu i wlasnych parametrow."""
from PyQt5 import QtCore
from PyQt5.QtCore import QTime
from PyQt5.QtWidgets import QDialog, QFormLayout, QComboBox, QLineEdit, QTimeEdit, QSpinBox, QDoubleSpinBox, \
    QDialogButtonBox, QVBoxLayout, QLabel, QWidget, QHBoxLayout, QPushButton, QFileDialog, QCheckBox

from src.model import builtin_tasks

CUSTOM = "Własne ustawienia"

# opis parametrow w formularzu: (etykieta, min, max, krok) dla liczb; lista opcji dla wyborow
PARAM_UI = {
    "display": ("Co widać na ekranie", ["dot", "cross", "image"]),
    "image": ("Obrazek (dla 'image')", "file_image"),
    "music": ("Muzyka (puste = cisza)", "file_audio"),
    "startle": ("Niespodziewany dźwięk", "bool"),
    "startle_from": ("Dźwięk najwcześniej (ułamek czasu)", 0.0, 1.0, 0.05),
    "startle_to": ("Dźwięk najpóźniej (ułamek czasu)", 0.0, 1.0, 0.05),
    "n": ("Poziom N (0 = litera-cel)", 0, 4, 1),
    "isi": ("Odstęp między literami [ms]", 500, 10000, 100),
    "show": ("Czas pokazania bodźca [ms]", 100, 5000, 50),
    "targets": ("Odsetek celów", 0.05, 0.9, 0.05),
    "target": ("Litera-cel (dla N = 0)", "text"),
    "fast_last": ("Faza presji: ostatnie [s] (0 = brak)", 0, 3600, 10),
    "isi_fast": ("Odstęp w fazie presji [ms]", 300, 10000, 100),
    "clock": ("Zegar odliczający", "bool"),
    "feedback": ("Komunikat 'Błąd!' po pomyłce", "bool"),
    "sounds": ("Liczba dźwięków rozpraszających", 0, 30, 1),
    "pattern": ("Ruch kropki", ["horizontal", "circle"]),
    "period": ("Czas jednego cyklu ruchu [ms]", 1000, 30000, 500),
    "amplitude": ("Zasięg ruchu (ułamek ekranu)", 0.05, 0.45, 0.05),
    "dot": ("Średnica kropki [px]", 6, 80, 2),
    "log_hz": ("Zapis pozycji kropki [razy/s]", 1, 60, 1),
    "isi1": ("Odstęp cyfr - poziom 1 [ms]", 800, 10000, 100),
    "isi2": ("Odstęp cyfr - poziom 2 [ms]", 800, 10000, 100),
    "congruent": ("Odsetek prób zgodnych (0 = zawsze inny kolor)", 0.0, 1.0, 0.05),
    "sound": ("Dźwięk błędu / przekroczenia czasu", "bool"),
    "mid_message": ("Komunikat presji w połowie zadania", "bool"),
}


class BuiltinStageDialog(QDialog):
    def __init__(self, parent=None):
        super(BuiltinStageDialog, self).__init__(parent)
        self.setWindowTitle("Add built-in stage")
        self.setMinimumWidth(560)
        self.param_widgets = {}

        layout = QVBoxLayout(self)
        top = QFormLayout()
        layout.addLayout(top)

        self.kind_combo = QComboBox()
        for kind, label in builtin_tasks.KIND_LABELS.items():
            self.kind_combo.addItem(label, kind)
        top.addRow("Rodzaj etapu:", self.kind_combo)

        self.variant_combo = QComboBox()
        top.addRow("Wariant:", self.variant_combo)

        self.name_edit = QLineEdit()
        top.addRow("Nazwa:", self.name_edit)

        self.duration_edit = QTimeEdit()
        self.duration_edit.setDisplayFormat("HH:mm:ss")
        top.addRow("Czas trwania:", self.duration_edit)

        self.type_label = QLabel("")
        top.addRow("Lista:", self.type_label)

        layout.addWidget(QLabel("Parametry:"))
        self.params_holder = QWidget()
        self.params_form = QFormLayout(self.params_holder)
        layout.addWidget(self.params_holder)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Dodaj")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.kind_combo.currentIndexChanged.connect(self.kind_changed)
        self.variant_combo.currentIndexChanged.connect(self.variant_changed)
        self.kind_changed()

    def kind(self):
        return self.kind_combo.currentData()

    def kind_changed(self):
        kind = self.kind()
        self.type_label.setText("Relax stimuli" if builtin_tasks.KIND_TYPE[kind] == "relax" else "Stress stimuli")
        self.build_params(kind)
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for v in builtin_tasks.VARIANTS:
            if v["kind"] == kind:
                self.variant_combo.addItem(v["name"], v)
        self.variant_combo.addItem(CUSTOM, None)
        self.variant_combo.blockSignals(False)
        self.variant_changed()

    def variant_changed(self):
        v = self.variant_combo.currentData()
        params = dict(builtin_tasks.DEFAULTS[self.kind()])
        if v:
            params.update(v["params"])
            self.name_edit.setText(v["name"])
            self.duration_edit.setTime(QTime.fromString(v["duration"]))
        else:
            self.name_edit.setText(builtin_tasks.KIND_LABELS[self.kind()])
            self.duration_edit.setTime(QTime(0, 3, 0))
        self.set_params(params)

    # ---------- formularz parametrow ----------

    def build_params(self, kind):
        while self.params_form.rowCount():
            self.params_form.removeRow(0)
        self.param_widgets = {}
        for key, default in builtin_tasks.DEFAULTS[kind].items():
            spec = PARAM_UI.get(key, (key, "text"))
            label = spec[0]
            if isinstance(spec[1], list):
                w = QComboBox()
                w.addItems(spec[1])
            elif spec[1] == "bool":
                w = QCheckBox()
            elif spec[1] in ("file_image", "file_audio"):
                w = FileField("Obrazy (*.png *.jpg *.jpeg *.bmp)" if spec[1] == "file_image"
                              else "Dźwięk (*.mp3 *.wav *.m4a *.wma)")
            elif spec[1] == "text":
                w = QLineEdit()
            elif isinstance(default, float):
                w = QDoubleSpinBox()
                w.setRange(spec[1], spec[2])
                w.setSingleStep(spec[3])
                w.setDecimals(2)
            else:
                w = QSpinBox()
                w.setRange(spec[1], spec[2])
                w.setSingleStep(spec[3])
            self.param_widgets[key] = w
            self.params_form.addRow(label + ":", w)

    def set_params(self, params):
        for key, w in self.param_widgets.items():
            value = params[key]
            if isinstance(w, QComboBox):
                w.setCurrentText(str(value))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(value))
            elif isinstance(w, (FileField, QLineEdit)):
                w.setText(str(value))
            else:
                w.setValue(value)

    def get_params(self):
        params = {}
        for key, w in self.param_widgets.items():
            default = builtin_tasks.DEFAULTS[self.kind()][key]
            if isinstance(w, QComboBox):
                params[key] = w.currentText()
            elif isinstance(w, QCheckBox):
                params[key] = int(w.isChecked())
            elif isinstance(w, (FileField, QLineEdit)):
                params[key] = w.text().strip()
            elif isinstance(default, float):
                params[key] = round(w.value(), 3)
            else:
                params[key] = int(w.value())
        return params

    def task_row(self):
        """[name, type, path, begin_time, end_time] dla tabeli tasks."""
        duration = self.duration_edit.time().toString("HH:mm:ss")
        if duration == "00:00:00":
            duration = "00:03:00"
        name = self.name_edit.text().strip() or builtin_tasks.KIND_LABELS[self.kind()]
        return builtin_tasks.task_row(name, self.kind(), self.get_params(), duration)


class FileField(QWidget):
    def __init__(self, file_filter):
        super(FileField, self).__init__()
        self.file_filter = file_filter
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        layout.addWidget(self.edit)
        browse = QPushButton("...")
        browse.setFixedWidth(40)
        browse.clicked.connect(self.browse)
        layout.addWidget(browse)

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Wybierz plik", "", self.file_filter)
        if path:
            self.edit.setText(path)

    def text(self):
        return self.edit.text()

    def setText(self, text):
        self.edit.setText(text)
