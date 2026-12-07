"""Tekst z reklamami (test glowny, ok. 10 min).

Badany czyta tekst strona po stronie (STRZALKA W PRAWO / SPACJA - dalej, STRZALKA W LEWO - wstecz).
Co `ad_min`-`ad_max` sekund na srodku ekranu pojawia sie reklama, ktora zaslania tekst.
Reklame trzeba zamknac, klikajac X w jej rogu; przycisk pojawia sie dopiero po `close_delay`-`close_delay_max` ms
(losowo, domyslnie 3-4 s; zapisany w isi_ms zdarzenia ad_show).
Dopoki reklama jest otwarta, nie da sie zmienic strony.

Tresci sa w plikach tekstowych (parametry `text` i `ads` w builtin_tasks.py), domyslnie
resources/teksty/tekst.txt i resources/teksty/reklamy.txt - mozna je podmienic bez zmian w kodzie:
  - tekst: akapity oddzielone pusta linia,
  - reklamy: kazda reklama oddzielona pusta linia, pierwsza linia = naglowek, reszta = tresc.

Zapis do trials.csv: page (numer strony i czas), text_end (doczytal do konca), ad_show, ad_close
(rt_ms = ile trwalo zamkniecie reklamy), ad_blocked_key (proba zmiany strony przy otwartej reklamie).
"""
import html
import os
import random

from PyQt5 import QtCore
from PyQt5.QtWidgets import QLabel, QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QApplication

from src.view.measurement_page_components.builtin_task_widget import BuiltinTaskWidget

NEXT_KEYS = (QtCore.Qt.Key_Right, QtCore.Qt.Key_Space, QtCore.Qt.Key_PageDown)
PREV_KEYS = (QtCore.Qt.Key_Left, QtCore.Qt.Key_PageUp)

AD_STYLE = """
QFrame#ad { background-color: #4a4038; border: 3px solid #ff9f43; border-radius: 10px; }
QLabel#ad_tag { color: #b0b0b0; font-family: Arial; font-size: 18px; background: transparent; }
QLabel#ad_title { color: #ffb86b; font-family: Arial; font-size: 40px; font-weight: bold; background: transparent; }
QLabel#ad_body { color: #e6e6e6; font-family: Arial; font-size: 26px; background: transparent; }
QPushButton#ad_close { color: #e6e6e6; background: #6a5a4c; font-family: Arial; font-size: 22px;
                       font-weight: bold; border: 1px solid #b0b0b0; border-radius: 4px; padding: 2px 10px; }
"""


def read_blocks(path):
    """Plik tekstowy -> lista blokow oddzielonych pusta linia."""
    if not path or not os.path.exists(path):
        print("error: missing text file", path)
        return []
    with open(path, encoding="utf-8-sig") as f:
        content = f.read().replace("\r\n", "\n")
    return [block.strip() for block in content.split("\n\n") if block.strip()]


def make_pages(paragraphs, page_chars):
    """Akapity -> strony do `page_chars` znakow (akapit nie jest dzielony miedzy strony)."""
    pages, current, size = [], [], 0
    for paragraph in paragraphs:
        title_only = len(current) == 1 and len(current[0]) < 80   # tytul zostaje z pierwszym akapitem
        if current and size + len(paragraph) > page_chars and not title_only:
            pages.append(current)
            current, size = [], 0
        current.append(paragraph)
        size += len(paragraph)
    if current:
        pages.append(current)
    return pages


class ReadingTaskWidget(BuiltinTaskWidget):
    def __init__(self):
        super(ReadingTaskWidget, self).__init__()
        layout = self.layout()
        self.text_label = QLabel("")
        self.text_label.setWordWrap(True)
        self.text_label.setTextFormat(QtCore.Qt.RichText)
        self.text_label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.text_label.hide()
        layout.addWidget(self.text_label, 0, QtCore.Qt.AlignHCenter)
        self.page_label = QLabel("")
        self.page_label.setAlignment(QtCore.Qt.AlignCenter)
        self.page_label.setStyleSheet("font-family: Arial; font-size: 20px; color: #9a9a9a; margin-top: 16px;")
        self.page_label.hide()
        layout.addWidget(self.page_label)

        # reklama: ramka na srodku ekranu, nad tekstem
        self.ad = QFrame(self)
        self.ad.setObjectName("ad")
        self.ad.setStyleSheet(AD_STYLE)
        ad_layout = QVBoxLayout()
        ad_layout.setContentsMargins(36, 20, 20, 36)
        self.ad.setLayout(ad_layout)
        top_row = QHBoxLayout()
        tag = QLabel("REKLAMA")
        tag.setObjectName("ad_tag")
        top_row.addWidget(tag)
        top_row.addStretch()
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("ad_close")
        self.close_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.close_btn.setFocusPolicy(QtCore.Qt.NoFocus)
        self.close_btn.clicked.connect(self.close_ad)
        top_row.addWidget(self.close_btn)
        ad_layout.addLayout(top_row)
        self.ad_title = QLabel("")
        self.ad_title.setObjectName("ad_title")
        self.ad_title.setWordWrap(True)
        self.ad_title.setAlignment(QtCore.Qt.AlignCenter)
        self.ad_body = QLabel("")
        self.ad_body.setObjectName("ad_body")
        self.ad_body.setWordWrap(True)
        self.ad_body.setAlignment(QtCore.Qt.AlignCenter)
        ad_layout.addStretch()
        ad_layout.addWidget(self.ad_title)
        ad_layout.addWidget(self.ad_body)
        ad_layout.addStretch()
        self.ad.hide()

        self.ad_timer = self.make_timer(self.show_ad)
        self.close_timer = self.make_timer(self.close_btn.show)
        self.pages = []
        self.page = 0
        self.ads = []
        self.ad_count = 0
        self.ad_shown_at = 0
        self.ad_close_times = []
        self.max_page_seen = 0
        self.text_end_logged = False

    def all_timers(self):
        return super(ReadingTaskWidget, self).all_timers() + [self.ad_timer, self.close_timer]

    # ---------- start / koniec ----------

    def begin(self):
        self.state = "running"
        self.instruction_label.hide()
        self.stimulus_label.hide()
        self.clock.start()
        self.log("task_start", expected=self.duration_ms, stimulus=self.task[3])
        self.end_timer.start(self.duration_ms)
        self.setCursor(QtCore.Qt.ArrowCursor)

        font = self.params["font"]
        # rozmiar ekranu (zaraz po showFullScreen() okno moze jeszcze miec stary rozmiar)
        screen = (self.screen() or QApplication.primaryScreen()).geometry()
        width = max(700, min(1300, int(screen.width() * 0.7)))
        page_chars = self.params["page_chars"]
        if page_chars <= 0:
            # automatycznie: tyle tekstu, ile zmiesci sie na ekranie (z zapasem na odstepy miedzy akapitami)
            lines = max(6, int((screen.height() - 260) / (font * 1.5)))
            page_chars = int(lines * width / (font * 0.5) * 0.7)
        self.pages = make_pages(read_blocks(self.params["text"]), page_chars) or \
            [["(Brak pliku z tekstem: %s)" % self.params["text"]]]
        self.log("phase", stimulus="pages", expected=len(self.pages), isi_ms=page_chars)
        self.ads = []
        for block in read_blocks(self.params["ads"]):
            lines = block.split("\n")
            self.ads.append((lines[0].strip(), " ".join(line.strip() for line in lines[1:])))
        self.page = 0
        self.max_page_seen = 0
        self.ad_count = 0
        self.ad_close_times = []
        self.text_end_logged = False
        self.text_label.setFixedWidth(width)
        self.text_label.setStyleSheet("font-family: Georgia, 'Times New Roman', serif; font-size: %dpx; "
                                      "color: #e6e6e6;" % font)
        self.text_label.show()
        self.page_label.show()
        self.show_page(0)
        self.schedule_ad()

    def finish(self, aborted=False):
        self.hide_reading()
        super(ReadingTaskWidget, self).finish(aborted)

    def stop(self):
        self.hide_reading()
        super(ReadingTaskWidget, self).stop()

    def hide_reading(self):
        self.ad.hide()
        self.text_label.hide()
        self.page_label.hide()
        self.stimulus_label.show()
        self.setCursor(QtCore.Qt.BlankCursor)

    # ---------- tekst ----------

    def show_page(self, index):
        self.page = max(0, min(index, len(self.pages) - 1))
        self.max_page_seen = max(self.max_page_seen, self.page)
        paragraphs = []
        for i, paragraph in enumerate(self.pages[self.page]):
            text = html.escape(paragraph).replace("\n", " ")
            if self.page == 0 and i == 0 and len(paragraph) < 80:
                text = "<b>%s</b>" % text   # tytul opowiadania
            paragraphs.append("<p style='margin-bottom:18px; line-height:140%%'>%s</p>" % text)
        body = "".join(paragraphs)
        self.text_label.setText(body)
        self.page_label.setText("Strona %d z %d     (STRZAŁKA W PRAWO – dalej, W LEWO – wstecz)"
                                % (self.page + 1, len(self.pages)))
        self.log("page", trial=self.page + 1, expected=len(self.pages))

    def keyPressEvent(self, event):
        key = event.key()
        if self.state == "running" and key in NEXT_KEYS + PREV_KEYS:
            if event.isAutoRepeat():
                return
            if self.ad.isVisible():
                self.log("ad_blocked_key", trial=self.ad_count)
                return
            if key in NEXT_KEYS:
                if self.page < len(self.pages) - 1:
                    self.show_page(self.page + 1)
                elif not self.text_end_logged:
                    self.text_end_logged = True
                    self.log("text_end", trial=self.page + 1)
            elif self.page > 0:
                self.show_page(self.page - 1)
            return
        super(ReadingTaskWidget, self).keyPressEvent(event)   # Esc - pominiecie zadania

    # ---------- reklamy ----------

    def schedule_ad(self):
        if self.ads and self.state == "running":
            delay = random.uniform(self.params["ad_min"], self.params["ad_max"]) * 1000
            self.ad_timer.start(int(delay))

    def show_ad(self):
        if self.state != "running" or not self.ads:
            return
        title, body = self.ads[self.ad_count % len(self.ads)]
        self.ad_count += 1
        self.ad_title.setText(title)
        self.ad_body.setText(body)
        w, h = int(self.width() * 0.6), int(self.height() * 0.5)
        self.ad.setGeometry((self.width() - w) // 2, (self.height() - h) // 2, w, h)
        self.close_btn.hide()
        self.ad.show()
        self.ad.raise_()
        self.ad_shown_at = self.clock.elapsed()
        close_delay = random.randint(self.params["close_delay"],
                                     max(self.params["close_delay"], self.params["close_delay_max"]))
        self.close_timer.start(close_delay)
        self.log("ad_show", trial=self.ad_count, stimulus=title, isi_ms=close_delay)

    def close_ad(self):
        if not self.ad.isVisible():
            return
        rt = self.clock.elapsed() - self.ad_shown_at
        self.ad.hide()
        self.ad_close_times.append(rt)
        self.log("ad_close", trial=self.ad_count, rt_ms=rt)
        self.setFocus()
        self.schedule_ad()

    # ---------- wynik ----------

    def score_percent(self):
        return None   # zadanie niepunktowane

    def summary(self):
        mean_close = round(sum(self.ad_close_times) / len(self.ad_close_times)) if self.ad_close_times else "-"
        return ["pages=%d/%d;ads=%d" % (self.max_page_seen + 1, len(self.pages), self.ad_count),
                "mean_ad_close_ms=%s" % mean_close]
