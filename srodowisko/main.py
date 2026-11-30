import os
import sys

# Domyslny backend Qt5 na Windows (DirectShow) nie otwiera plikow MP4.
# Media Foundation odtwarza je bez dodatkowych kodekow - musi byc ustawione przed QApplication.
os.environ.setdefault("QT_MULTIMEDIA_PREFERRED_PLUGINS", "windowsmediafoundation")

from PyQt5.QtWidgets import QApplication
from src.controller import Controller
from src.view import style_sheet


def main():
    # sciezki "resources/..." sa wzgledne - ustaw folder programu jako biezacy,
    # zeby dzialalo niezaleznie od tego, skad program jest uruchomiony (VS Code, PyCharm, skrot)
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    app = QApplication(sys.argv)
    app.setStyleSheet(style_sheet.style)
    controller = Controller()
    controller.main_window.show()
    app.exec()
    controller.configuration_settings.close_connection()
    sys.exit(0)


if __name__ == '__main__':
    main()
