"""Laczy ekran startowy z oknem sesji.

Przebieg kalibracji i testu glownego jest w src/model/study.py - nie ma juz ekranu do ukladania etapow
(Settings) ani bazy konfiguracji. Stare pliki (settings_page.py, measurement_page.py, calibration_window.py,
configuration_settings.py) nie sa juz uzywane.
"""
from PyQt5.QtWidgets import QStackedLayout

from src.model import study
from src.view.main_window import MainWindow
from src.view.session_window import SessionWindow
from src.view.welcome_page import WelcomePage


class Controller:
    def __init__(self):
        study.validate()   # literowka w nazwie wariantu = blad od razu przy starcie, a nie w trakcie badania

        self.main_window = MainWindow()
        self.layout = QStackedLayout()
        self.main_window.setLayout(self.layout)

        self.welcome_page = WelcomePage()
        self.layout.addWidget(self.welcome_page)
        self.welcome_page.start_part.connect(self.start_part)

        self.session_window = SessionWindow()
        self.session_window.finished.connect(self.part_finished)

    def start_part(self, part, folder, code):
        screen = self.main_window.screen()   # badanie na monitorze, na ktorym jest ekran startowy
        self.main_window.hide()
        self.session_window.run(part, study.STUDIES[part], folder, code, screen)

    def part_finished(self, part, aborted):
        self.main_window.show()
        self.welcome_page.mark_done(part, aborted)
