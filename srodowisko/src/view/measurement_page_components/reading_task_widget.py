"""Tekst z reklamami (test glowny, ok. 10 min).

Badany czyta tekst strona po stronie (STRZALKA W PRAWO / SPACJA - dalej, STRZALKA W LEWO - wstecz).
Co `ad_min`-`ad_max` sekund na srodku ekranu pojawia sie reklama, ktora zaslania tekst.
Reklame trzeba zamknac, klikajac X w jej rogu; przycisk pojawia sie dopiero po `close_delay`-`close_delay_max` ms
(losowo, domyslnie 3-4 s; zapisany w isi_ms zdarzenia ad_show).
Dopoki reklama jest otwarta, nie da sie zmienic strony.

Tresci (parametry w builtin_tasks.py) mozna podmienic bez zmian w kodzie:
  - `text` (resources/teksty/tekst.txt): akapity oddzielone pusta linia,
  - `ads` (resources/teksty/reklamy.txt): reklamy oddzielone pusta linia, 1. linia = naglowek, reszta = tresc.

Strony: tekst jest dzielony tak, zeby kazda strona NAPRAWDE miescila sie w oknie - wysokosc jest mierzona
(QTextDocument z ta sama czcionka i szerokoscia), a nie szacowana z liczby znakow.

Zapis do trials.csv: page (numer strony i czas), text_end (doczytal do konca), ad_show, ad_close
(rt_ms = ile trwalo zamkniecie reklamy), ad_blocked_key (proba zmiany strony przy otwartej reklamie).
"""
import html
import math
import os
import random
import re

from PyQt5 import QtCore
from PyQt5.QtGui import QFont, QTextDocument
from PyQt5.QtWidgets import QLabel, QFrame, QVBoxLayout, QHBoxLayout, QPushButton

from src.view.measurement_page_components.builtin_task_widget import BuiltinTaskWidget

NEXT_KEYS = (QtCore.Qt.Key_Right, QtCore.Qt.Key_Space, QtCore.Qt.Key_PageDown)
PREV_KEYS = (QtCore.Qt.Key_Left, QtCore.Qt.Key_PageUp)
TEXT_FONT = "Georgia"
PAGE_RESERVE = 170      # [px] miejsce na numer strony i marginesy nad/pod tekstem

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
    """Stary podzial wedlug liczby znakow (gdy page_chars > 0). Domyslnie strony sa mierzone - paginate()."""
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


def page_html(paragraphs, first_page):
    """HTML jednej strony - ten sam do wyswietlenia i do mierzenia wysokosci."""
    out = []
    for i, paragraph in enumerate(paragraphs):
        text = html.escape(paragraph).replace("\n", " ")
        if first_page and i == 0 and len(paragraph) < 80:
            text = "<b>%s</b>" % text   # tytul opowiadania
        out.append("<p style='margin-bottom:18px; line-height:140%%'>%s</p>" % text)
    return "".join(out)


class ReadingTaskWidget(BuiltinTaskWidget):
    def __init__(self):
        super(ReadingTaskWidget, self).__init__()
        # to zadanie nie uzywa paska, zegara ani komunikatow - nie rezerwujemy na nie miejsca
        for widget in (self.hud, self.clock_label, self.warning_label, self.answer_label, self.legend_label):
            policy = widget.sizePolicy()
            policy.setRetainSizeWhenHidden(False)
            widget.setSizePolicy(policy)

        self.text_label = QLabel("")
        self.text_label.setWordWrap(True)
        self.text_label.setTextFormat(QtCore.Qt.RichText)
        self.text_label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.text_label.hide()
        self.insert_content(self.text_label, QtCore.Qt.AlignHCenter)
        self.page_label = QLabel("")
        self.page_label.setAlignment(QtCore.Qt.AlignCenter)
        self.page_label.setStyleSheet("font-family: Arial; font-size: 20px; color: #9a9a9a; margin-top: 16px;")
        self.page_label.hide()
        self.insert_content(self.page_label)

        # reklama: ramka na srodku ekranu, nad tekstem
        self.ad = QFrame(self)
        self.ad.setObjectName("ad")
        self.ad.setStyleSheet(AD_STYLE)
        ad_layout = QVBoxLayout()
        ad_layout.setContentsMargins(24, 16, 16, 24)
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
        # przycisk ukryty, ale zajmuje miejsce - ramka nie przeskakuje, gdy sie pojawia
        policy = self.close_btn.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.close_btn.setSizePolicy(policy)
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
        self.layout_timer = self.make_timer(self.layout_pages)
        self.paragraphs = []
        self.pages = []
        self.page = 0
        self.ads = []
        self.ad_count = 0
        self.ad_shown_at = 0
        self.ad_close_times = []
        self.max_page_seen = 0
        self.text_end_logged = False
        self.laid_out_size = None

    def all_timers(self):
        return super(ReadingTaskWidget, self).all_timers() + [self.ad_timer, self.close_timer, self.layout_timer]

    # ---------- start / koniec ----------

    def begin(self):
        self.state = "running"
        for widget in (self.instruction_label, self.stimulus_label, self.hud, self.clock_label,
                       self.warning_label, self.answer_label, self.legend_label):
            widget.hide()
        self.clock.start()
        self.log("task_start", expected=self.duration_ms, stimulus=self.task[3])
        self.end_timer.start(self.duration_ms)
        self.setCursor(QtCore.Qt.ArrowCursor)

        self.paragraphs = read_blocks(self.params["text"]) or ["(Brak pliku z tekstem: %s)" % self.params["text"]]
        self.ads = []
        for block in read_blocks(self.params["ads"]):
            lines = block.split("\n")
            self.ads.append((lines[0].strip(), " ".join(line.strip() for line in lines[1:])))
        self.pages = []
        self.page = 0
        self.max_page_seen = 0
        self.ad_count = 0
        self.ad_close_times = []
        self.text_end_logged = False
        self.laid_out_size = None
        # podzial na strony dopiero, gdy okno ma juz pelnoekranowy rozmiar
        self.layout_timer.start(150)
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
        for widget in (self.clock_label, self.answer_label):
            widget.show()
        self.setCursor(QtCore.Qt.BlankCursor)

    # ---------- strony ----------

    def text_width(self):
        return max(500, min(1300, int(self.width() * 0.7)))

    def measure(self, paragraphs, first_page, width):
        """Wysokosc [px], jaka zajmie strona z tymi akapitami (ta sama czcionka, szerokosc i HTML co na ekranie)."""
        doc = QTextDocument()
        font = QFont(TEXT_FONT)
        font.setPixelSize(self.params["font"])
        doc.setDefaultFont(font)
        doc.setTextWidth(width)
        doc.setHtml(page_html(paragraphs, first_page))
        return doc.size().height()

    def paginate(self, width, max_height):
        """Akapity -> strony, z ktorych kazda miesci sie w max_height. Za dlugi akapit jest dzielony na zdania."""
        pieces = []
        for paragraph in self.paragraphs:
            if self.measure([paragraph], False, width) <= max_height:
                pieces.append(paragraph)
                continue
            chunk = ""
            for sentence in re.split(r"(?<=[.!?…])\s+", paragraph):
                candidate = (chunk + " " + sentence).strip()
                if chunk and self.measure([candidate], False, width) > max_height:
                    pieces.append(chunk)
                    chunk = sentence
                else:
                    chunk = candidate
            if chunk:
                pieces.append(chunk)
        pages, current = [], []
        for piece in pieces:
            trial = current + [piece]
            if current and self.measure(trial, not pages, width) > max_height:
                pages.append(current)
                current = [piece]
            else:
                current = trial
        if current:
            pages.append(current)
        return pages

    def layout_pages(self):
        """Podzial na strony wedlug rzeczywistej wielkosci okna. Zachowuje miejsce w tekscie przy zmianie rozmiaru."""
        if self.state != "running":
            return
        first_piece = self.pages[self.page][0] if self.pages else None
        width = self.text_width()
        max_height = max(200, self.height() - PAGE_RESERVE) * 0.95   # 5% zapasu na marginesy QLabel
        if self.params["page_chars"] > 0:
            self.pages = make_pages(self.paragraphs, self.params["page_chars"])
        else:
            self.pages = self.paginate(width, max_height)
        self.laid_out_size = self.size()
        self.text_label.setFixedWidth(width)
        self.text_label.setStyleSheet("font-family: %s, 'Times New Roman', serif; font-size: %dpx; color: #e6e6e6;"
                                      % (TEXT_FONT, self.params["font"]))
        # stala wysokosc pola tekstu = najwyzsza strona: uklad (wysrodkowany sprezynami) sam z siebie daje
        # etykiecie tylko jej "preferowana" wysokosc i ucinal dol strony; stala wysokosc = numer strony nie skacze
        tallest = 0
        for number, page in enumerate(self.pages):
            html_text = page_html(page, number == 0)
            self.text_label.setText(html_text)
            tallest = max(tallest, self.text_label.heightForWidth(width),
                          self.measure(page, number == 0, width))
        self.text_label.setFixedHeight(int(min(math.ceil(tallest) + 4, max(200, self.height() - PAGE_RESERVE))))
        self.log("phase", stimulus="pages", expected=len(self.pages), isi_ms=int(max_height),
                 x_px=self.width(), y_px=self.height())
        new_page = 0
        if first_piece is not None:
            for i, page in enumerate(self.pages):
                if any(first_piece in piece or piece in first_piece for piece in page):
                    new_page = i
                    break
        self.text_label.show()
        self.page_label.show()
        self.show_page(new_page)

    def resizeEvent(self, event):
        super(ReadingTaskWidget, self).resizeEvent(event)
        if self.state == "running" and self.laid_out_size is not None and self.size() != self.laid_out_size:
            self.layout_timer.start(150)
        if self.ad.isVisible():
            self.place_ad()

    def show_page(self, index):
        self.page = max(0, min(index, len(self.pages) - 1))
        self.max_page_seen = max(self.max_page_seen, self.page)
        self.text_label.setText(page_html(self.pages[self.page], self.page == 0))
        self.page_label.setText("Strona %d z %d     (STRZAŁKA W PRAWO – dalej, W LEWO – wstecz)"
                                % (self.page + 1, len(self.pages)))
        self.log("page", trial=self.page + 1, expected=len(self.pages))

    def keyPressEvent(self, event):
        key = event.key()
        if self.state == "running" and key in NEXT_KEYS + PREV_KEYS:
            if event.isAutoRepeat() or not self.pages:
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
        self.place_ad()
        self.close_btn.hide()
        self.ad.show()
        self.ad.raise_()
        self.ad_shown_at = self.clock.elapsed()
        close_delay = random.randint(self.params["close_delay"],
                                     max(self.params["close_delay"], self.params["close_delay_max"]))
        self.close_timer.start(close_delay)
        self.log("ad_show", trial=self.ad_count, stimulus=title, isi_ms=close_delay)

    def place_ad(self):
        """Reklama na srodku okna (takze po zmianie rozmiaru okna)."""
        w, h = int(self.width() * 0.6), int(self.height() * 0.5)
        self.ad.setGeometry((self.width() - w) // 2, (self.height() - h) // 2, w, h)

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
