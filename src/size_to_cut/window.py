"""The Christmas card workspace."""
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QFileDialog, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from commonUtils.ui.pyside import resizable_scroll_area
from commonUtils.ui.pyside.wheel_policy import install_value_wheel_policy

from . import APP_NAME, __version__
from .cards import Card, LEVELS, SHEETS, SIZES, SWATCHES, TEMPLATES, load_presets, write_presets
from .export import export
from .gallery import Gallery, sample
from .preview import Preview
from .style import STYLE, icon


def box(layout=QVBoxLayout, name="", margins=(0, 0, 0, 0), gap=8):
    widget = QWidget()
    widget.setObjectName(name)
    content = layout(widget)
    content.setContentsMargins(*margins)
    content.setSpacing(gap)
    return widget, content


def label(text, style="caption"):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def line(layout):
    divider = QFrame()
    divider.setObjectName("divider")
    divider.setFixedHeight(1)
    layout.addWidget(divider)


def button(text, slot, image="", style=""):
    widget = QPushButton(text)
    if image:
        widget.setIcon(icon(image))
        widget.setIconSize(QSize(17, 17))
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(slot)
    return widget


class Choice(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#506c63"), 1.6))
        x, y = self.width() - 16, self.height() // 2
        p.drawLine(x-4, y-2, x, y+2)
        p.drawLine(x, y+2, x+4, y-2)
        p.end()


def combo(name, items, slot=None):
    field = Choice()
    field.setAccessibleName(name)
    field.addItems(list(items))
    if slot:
        field.currentIndexChanged.connect(slot)
    return field


def slider(name, minimum, slot):
    widget = QSlider(Qt.Orientation.Horizontal)
    widget.setRange(minimum, 100)
    widget.setAccessibleName(name)
    widget.setMinimumHeight(24)
    widget.valueChanged.connect(slot)
    return widget


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        install_value_wheel_policy()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icon("logo"))
        self.resize(1280, 850)
        self.setMinimumSize(920, 630)
        self.setStyleSheet(STYLE)
        self.card = Card()
        root, column = box(name="root", gap=0)
        self.setCentralWidget(root)
        column.addWidget(self.header())
        line(column)
        body, row = box(QHBoxLayout, gap=0)
        column.addWidget(body, 1)
        row.addWidget(self.library())
        row.addWidget(self.canvas(), 1)
        row.addWidget(self.inspector())
        self.apply(self.card)

    def header(self):
        top, row = box(QHBoxLayout, "top", (21, 13, 20, 13), 12)
        mark = label("")
        mark.setPixmap(icon("logo").pixmap(QSize(32, 32)))
        row.addWidget(mark)
        row.addWidget(label(APP_NAME, "brand"))
        row.addSpacing(12)
        row.addWidget(label("Cards    /    Christmas", "muted"))
        row.addStretch()
        self.presets = button("Presets", self.open_presets, "library")
        row.addWidget(self.presets)
        save = button("Save preset", self.save, "save")
        save.setShortcut(QKeySequence.StandardKey.Save)
        row.addWidget(save)
        self.export_button = button("Export files", self.export_files, "export", "primary")
        row.addWidget(self.export_button)
        self.more = button("•••", self.menu, style="text")
        self.more.setToolTip("Updates and help")
        self.more.setAccessibleName("Updates and help")
        row.addWidget(self.more)
        return top

    def menu(self):
        from .updates import check_updates
        menu = QMenu(self)
        menu.addAction(f"Check for updates…  (v{__version__})", lambda: check_updates(self))
        menu.addAction("How to make a card", self.help)
        menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        menu.deleteLater()

    def help(self):
        from .export import guide
        from .geometry import pattern
        QMessageBox.information(self, "How to make this card", guide(pattern(self.card)))

    def library(self):
        side, column = box(name="side", margins=(15, 20, 12, 0), gap=12)
        side.setFixedWidth(284)
        heading, row = box(QHBoxLayout, margins=(4, 0, 6, 0))
        row.addWidget(label("Christmas", "heading"))
        row.addStretch()
        self.count = label("", "muted")
        row.addWidget(self.count)
        column.addWidget(heading)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search designs")
        self.search.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        column.addWidget(self.search)
        self.level = combo("Difficulty", ["All levels", *LEVELS], self.filter)
        column.addWidget(self.level)
        self.gallery = Gallery()
        self.gallery.currentRowChanged.connect(self.select)
        self.empty = label("No matching designs", "muted")
        column.addWidget(self.empty)
        column.addWidget(self.gallery, 1)
        self.filter()
        return side

    def filter(self):
        count = self.gallery.filter(self.search.text(), self.level.currentIndex())
        self.count.setText(f"{count} design" + ("" if count == 1 else "s"))
        self.empty.setVisible(not count)

    def select(self, index):
        if index >= 0:
            chosen = sample(TEMPLATES[index])
            self.apply(replace(self.card, design=chosen.design, paper=chosen.paper, insert=chosen.insert))

    def canvas(self):
        board, column = box(name="board", margins=(20, 20, 20, 21), gap=6)
        self.title = label("", "title")
        self.subtitle = label("", "muted")
        for text in (self.title, self.subtitle):
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            column.addWidget(text)
        switches, row = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        group = QButtonGroup(self)
        for i, name in enumerate(("3D preview", "Cut layout")):
            choice = button(name, lambda checked, flat=bool(i): self.switch(flat), style="switch")
            choice.setCheckable(True)
            choice.setChecked(i == 0)
            group.addButton(choice)
            row.addWidget(choice)
            if i == 0:
                self.show_preview = choice
        column.addSpacing(7)
        column.addWidget(switches, 0, Qt.AlignmentFlag.AlignHCenter)
        self.preview = Preview()
        column.addWidget(self.preview, 1)
        self.legend = label("Solid   Cut      ·      Blue   Score      ·      Pink   Pen", "caption")
        self.legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.legend.hide()
        column.addWidget(self.legend)
        self.fold_bar, row = box(QHBoxLayout)
        self.fold_bar.setMaximumWidth(480)
        self.fold_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.opening = slider("Open card", 0, self.open_card)
        self.opening.setMinimumWidth(155)
        row.addWidget(button("Closed", lambda: self.opening.setValue(0), style="text"))
        row.addWidget(self.opening, 1)
        row.addWidget(button("Open", lambda: self.opening.setValue(100), style="text"))
        column.addWidget(self.fold_bar, 0, Qt.AlignmentFlag.AlignHCenter)
        self.fold_bar.setMinimumWidth(260)
        self.description = label("", "muted")
        self.description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description.setWordWrap(True)
        column.addWidget(self.description)
        return board

    def switch(self, flat):
        self.preview.flat = flat
        self.legend.setVisible(flat)
        self.fold_bar.setVisible(not flat)
        self.refresh()

    def open_card(self, value):
        self.preview.opening = value
        self.preview.update()

    def inspector(self):
        area = resizable_scroll_area(framed=False)
        area.setFixedWidth(302)
        tools, column = box(name="tools", margins=(20, 20, 20, 20), gap=9)
        area.setWidget(tools)
        heading, row = box(QHBoxLayout)
        row.addWidget(label("Customize", "heading"))
        row.addStretch()
        row.addWidget(button("Reset", self.reset, style="text"))
        column.addWidget(heading)
        self.size = combo("Finished size", [f"{key}    {w:g} × {h:g} in" if key != "5 × 7" else "5 × 7 in"
                                            for key, (w, h) in SIZES.items()], self.edit)
        self.sheet = combo("Sheet", SHEETS, self.edit)
        self.fold = combo("Fold", ["Single fold", "Tri-fold · hidden star"], self.edit)
        self.mount = combo("Backing", ["Corner slots", "Tape or glue"], self.edit)
        for title, field in (("Finished card", self.size), ("Sheet size", self.sheet)):
            column.addWidget(label(title))
            column.addWidget(field)
        self.fit = label("", "muted")
        self.fit.setWordWrap(True)
        column.addWidget(self.fit)
        column.addWidget(label("Fold"))
        column.addWidget(self.fold)
        column.addWidget(label("Backing"))
        column.addWidget(self.mount)
        column.addSpacing(4)
        line(column)
        column.addWidget(label("Paper colors", "section"))
        self.swatches = {}
        for key, name in (("paper", "Card"), ("insert", "Insert")):
            strip, row = box(QHBoxLayout, gap=4)
            row.addWidget(label(name))
            row.addStretch()
            for title, color in [*SWATCHES.items(), ("Custom", None)]:
                pick = button("" if color else "+", lambda checked, k=key, c=color: self.color(k, c))
                pick.setFixedSize(20, 20)
                pick.setToolTip(f"{name} · {title}")
                pick.setAccessibleName(pick.toolTip())
                self.swatches[key, color] = pick
                row.addWidget(pick)
            column.addWidget(strip)
        scale, row = box(QHBoxLayout)
        row.addWidget(label("Design size"))
        row.addStretch()
        self.scale_value = label("", "muted")
        row.addWidget(self.scale_value)
        column.addWidget(scale)
        self.scale = slider("Design size", 60, self.edit)
        column.addWidget(self.scale)
        line(column)
        column.addWidget(label("Personalize", "section"))
        column.addWidget(label("Front greeting · pen"))
        self.greeting = QLineEdit()
        self.greeting.setMaxLength(40)
        self.greeting.setPlaceholderText("Leave blank for cut only")
        self.greeting.textChanged.connect(self.edit)
        column.addWidget(self.greeting)
        inside, row = box(QHBoxLayout)
        row.addWidget(label("Inside · print & trim"))
        row.addStretch()
        row.addWidget(button("View inside", self.view_inside, style="text"))
        column.addWidget(inside)
        self.name = QLineEdit()
        self.name.setMaxLength(32)
        self.name.setPlaceholderText("Recipient (optional)")
        self.name.textChanged.connect(self.edit)
        column.addWidget(self.name)
        self.message = QPlainTextEdit()
        self.message.setAccessibleName("Inside message, up to 400 characters")
        self.message.setFixedHeight(86)
        self.message.setPlaceholderText("Your message")
        self.message.textChanged.connect(self.edit)
        column.addWidget(self.message)
        tip = label("400 characters max. Clear both fields to skip printing.", "muted")
        tip.setWordWrap(True)
        column.addWidget(tip)
        column.addStretch()
        return area

    def view_inside(self):
        self.show_preview.click()
        self.opening.setValue(100)

    def reset(self):
        self.apply(sample(self.card.template))

    def color(self, key, color):
        if color is None:
            picked = QColorDialog.getColor(QColor(getattr(self.card, key)), self)
            if not picked.isValid():
                return
            color = picked.name()
        self.card = replace(self.card, **{key: color})
        self.refresh()

    def apply(self, card):
        self.card = card
        for field, index in ((self.size, list(SIZES).index(card.size)),
                             (self.sheet, list(SHEETS).index(card.sheet)),
                             (self.fold, int(card.trifold)), (self.mount, int(not card.slots))):
            with QSignalBlocker(field):
                field.setCurrentIndex(index)
        for field, value in ((self.greeting, card.greeting), (self.name, card.name)):
            with QSignalBlocker(field):
                field.setText(value)
        with QSignalBlocker(self.message):
            self.message.setPlainText(card.message)
        with QSignalBlocker(self.scale):
            self.scale.setValue(card.scale)
        self.opening.setValue(0)
        self.refresh()

    def edit(self):
        message = self.message.toPlainText()
        if len(message) > 400:
            message = message[:400]
            with QSignalBlocker(self.message):
                self.message.setPlainText(message)
        self.card = replace(self.card, size=list(SIZES)[self.size.currentIndex()],
                            sheet=self.sheet.currentText(), trifold=bool(self.fold.currentIndex()),
                            slots=not self.mount.currentIndex(), scale=self.scale.value(),
                            greeting=self.greeting.text(), name=self.name.text(), message=message)
        self.refresh()

    def refresh(self):
        card = self.card
        self.preview.card = card
        self.preview.update()
        self.title.setText(card.template["title"])
        self.subtitle.setText(f'{card.template["level"]}   ·   {self.size.currentText()}')
        self.scale_value.setText(f"{card.scale}%")
        for (key, color), pick in self.swatches.items():
            current = getattr(card, key)
            active = current == color or (not color and current not in SWATCHES.values())
            stroke = "2px solid #2b8166" if active else "1px solid #c8cfc9"
            fill = color or (current if active else "#ffffff")
            ink = "#ffffff" if QColor(fill).lightness() < 150 else "#153d32"
            pick.setText(("✓" if active else "") if color else "+")
            pick.setStyleSheet(f"QPushButton {{padding:0; min-height:0; border-radius:10px;"
                               f"background:{fill}; border:{stroke}; color:{ink};}}")
        w, h = card.blank
        hint = f"Flat card  {w:.1f} × {h:.1f} mm"
        if not card.fits:
            hint += "\nChoose a larger sheet or a smaller card."
        self.fit.setText(hint)
        self.fit.setStyleSheet("color:#61746d" if card.fits else "color:#ad3c30")
        self.export_button.setEnabled(card.fits)
        note = "Standard mat   ·   " + ("2 inserts" if card.trifold else "1 insert")
        if not self.preview.flat:
            note = "Slide to open both folds" if card.trifold else "Slide to open the card"
        if card.insert == card.paper:
            note = "Choose contrasting papers to see the design."
        self.description.setText(note)

    def read_presets(self):
        try:
            return load_presets()
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.warning(self, "Cannot read presets", str(error))
            return None

    def save(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name", text=self.card.template["title"])
        name = name.strip()
        if not ok or not name:
            return
        saved = self.read_presets()
        if saved is None:
            return
        if name in saved and QMessageBox.question(self, "Replace preset?", name) != QMessageBox.StandardButton.Yes:
            return
        saved[name] = self.card
        try:
            write_presets(saved)
            self.description.setText("Preset saved")
        except OSError as error:
            QMessageBox.warning(self, "Cannot save preset", str(error))

    def open_presets(self):
        saved = self.read_presets()
        if saved is None:
            return
        if not saved:
            QMessageBox.information(self, "Presets", "Use Save preset to keep your first card.")
            return
        menu = QMenu(self)
        for name in sorted(saved, key=str.casefold):
            menu.addAction(name.replace("&", "&&")).setData(name)
        action = menu.exec(self.presets.mapToGlobal(self.presets.rect().bottomLeft()))
        if action:
            self.load(saved[action.data()])
        menu.deleteLater()

    def load(self, card):
        self.search.clear()
        self.level.setCurrentIndex(0)
        with QSignalBlocker(self.gallery):
            self.gallery.setCurrentRow(TEMPLATES.index(card.template))
        self.gallery.scrollToItem(self.gallery.currentItem())
        self.apply(card)

    def export_files(self):
        folder = QFileDialog.getExistingDirectory(self, "Create a card folder in…")
        if not folder:
            return
        try:
            target = export(self.card, Path(folder))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot export", str(error))
            return
        QMessageBox.information(self, "Card files ready",
                                f"Saved to {target}\n\nFor a blade only, use cut-only.svg and fold by hand."
                                "\n\nFor card.svg, change blue lines to Score "
                                "or delete them before cutting. Set any greeting to Pen. "
                                "Attach the card layers. See Instructions.txt for assembly.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
