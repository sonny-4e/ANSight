import os
import sys

# Domyslny backend Qt5 na Windows (DirectShow) nie otwiera plikow MP4.
# Media Foundation odtwarza je bez dodatkowych kodekow - musi byc ustawione przed QApplication.
os.environ.setdefault("QT_MULTIMEDIA_PREFERRED_PLUGINS", "windowsmediafoundation")


def ui_scale():
    """Skala interfejsu wzgledem ekranu 1920x1080, dla ktorego sa dobrane rozmiary czcionek i ramek.

    Bez tego na monitorze 2560x1440 (skalowanie Windows 100%) wszystko jest drobne i zbite na srodku.
    Liczone z rozdzielczosci glownego monitora. Tylko powiekszanie (1.0-2.0): Qt5 zle rysuje przy skali < 1,
    a na mniejszych ekranach (np. 1366x768) uklad i tak sie miesci.
    Recznie: zmienna srodowiskowa ANSIGHT_SKALA, np. ANSIGHT_SKALA=1 wylacza skalowanie.
    """
    if os.environ.get("ANSIGHT_SKALA"):
        return float(os.environ["ANSIGHT_SKALA"].replace(",", "."))
    try:
        import ctypes
        hdc = ctypes.windll.user32.GetDC(None)
        height = ctypes.windll.gdi32.GetDeviceCaps(hdc, 117)   # DESKTOPVERTRES - fizyczne piksele
        ctypes.windll.user32.ReleaseDC(None, hdc)
    except (AttributeError, OSError):
        return 1.0                                              # nie Windows - bez skalowania
    return min(2.0, max(1.0, round(height / 1080.0, 3))) if height > 0 else 1.0


# musi byc ustawione przed QApplication; nie nadpisujemy QT_SCALE_FACTOR ustawionego recznie
if "QT_SCALE_FACTOR" not in os.environ:
    _scale = ui_scale()
    if abs(_scale - 1.0) > 0.05:
        os.environ["QT_SCALE_FACTOR"] = str(_scale)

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
    sys.exit(0)


if __name__ == '__main__':
    main()
