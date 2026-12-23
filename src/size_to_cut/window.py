"""The Christmas card workspace."""
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QStackedWidget, QPushButton, QSizePolicy, QSlider, QSpinBox, QSplitter, QVBoxLayout, QWidget,
)

from commonUtils.ui.pyside import resizable_scroll_area
from commonUtils.ui.pyside.side_pane import PaneWidthStore, fit_splitter_side
from commonUtils.ui.pyside.wheel_policy import install_value_wheel_policy

from . import APP_NAME, __version__
from .cards import (BORDERS, COLLECTIONS, FOIL, FONTS, INSERT_STOCKS, LETTER, LEVELS, SHEETS, SIZES, SWATCHES,
                    TEMPLATES, VARIANTS, Card, load_presets, write_presets)
from .environment import user_folder
from .geometry import pattern
from .export import export
from .gallery import ENTRIES, Gallery, sample
from .sampler import NOTES, SAMPLE, coupon, export_sample
from .preview import PairPreview, Preview
from .letter import HALVES, TITLE, LetterPair, export_pair
from .style import STYLE, icon
from .stock import CRICUT, PACKS, Papers, color_name, stock_label
from .sheets import layouts, sheets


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
        self.card = sample(TEMPLATES[0])
        self.papers = Papers()
        root, column = box(name="root", gap=0)
        self.setCentralWidget(root)
        column.addWidget(self.header())
        line(column)
        body, row = box(QHBoxLayout, gap=0)
        column.addWidget(body, 1)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.library())
        self.views = QStackedWidget()
        self.views.addWidget(self.canvas())
        self.views.addWidget(self.test_view())
        self.splitter.addWidget(self.views)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setHandleWidth(7)
        self.splitter.handle(1).setToolTip("Drag for more designs · Double-click to reset")
        self.gallery_width = fit_splitter_side(
            self.splitter, 0, lambda: 284, store=PaneWidthStore(user_folder() / "panes.json"), key="gallery")
        row.addWidget(self.splitter, 1)
        self.controls = self.inspector()
        row.addWidget(self.controls)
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
        self.pair_button = button("2 on Letter", self.pair_cards)
        self.pair_button.setToolTip("Choose two card presets for one 8½ × 11 in white sheet")
        row.addWidget(self.pair_button)
        self.presets = button("Presets", self.open_presets, "library")
        row.addWidget(self.presets)
        self.save_button = button("Save preset", self.save, "save")
        self.save_button.setShortcut(QKeySequence.StandardKey.Save)
        row.addWidget(self.save_button)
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
        from .guide import guide
        if self.views.currentIndex():
            QMessageBox.information(self, "Test cut", NOTES)
        elif self.card.fits:
            QMessageBox.information(self, "How to make this card", guide(pattern(self.card)))
        else:
            QMessageBox.information(self, "Choose a larger sheet", self.fit.text())

    def library(self):
        side, column = box(name="side", margins=(15, 20, 12, 0), gap=12)
        side.setMinimumWidth(284)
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
        selectors, choices = box(QHBoxLayout, gap=6)
        self.collection = combo("Collection", ["All", *COLLECTIONS, "Tools"], self.filter)
        self.level = combo("Difficulty", ["All levels", *LEVELS], self.filter)
        self.level.setToolTip("Filter by the difficulty of the original design")
        choices.addWidget(self.collection, 1)
        choices.addWidget(self.level, 1)
        column.addWidget(selectors)
        self.gallery = Gallery()
        self.gallery.currentRowChanged.connect(self.select)
        self.empty = label("No matching designs", "muted")
        column.addWidget(self.empty)
        column.addWidget(self.gallery, 1)
        self.filter()
        return side

    def filter(self):
        count = self.gallery.filter(self.search.text(), self.level.currentIndex(), self.collection.currentText())
        cards = count - int(not self.gallery.isRowHidden(0))
        self.count.setText("Test cut" if count and not cards else f"{cards} design" + ("" if cards == 1 else "s"))
        self.empty.setVisible(not count)

    def test_view(self):
        area = resizable_scroll_area(framed=False)
        board, column = box(name="board", margins=(28, 28, 28, 28), gap=18)
        area.setWidget(board)
        column.addWidget(label("Cardstock test cut", "title"))
        column.addWidget(label("95 × 56 mm   ·   One scrap   ·   Blade only", "muted"))
        tile = QPixmap(570, 336)
        tile.fill(QColor("#165746"))
        painter = QPainter(tile)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(6, 6)
        painter.fillPath(coupon(), QColor("white"))
        painter.end()
        image = label("")
        image.setPixmap(tile)
        image.setScaledContents(False)
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image.setMaximumSize(570, 336)
        image.setMinimumSize(570, 336)
        image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        column.addWidget(image, 1)
        text = label(NOTES)
        text.setWordWrap(True)
        column.addWidget(text)
        column.addWidget(button("Back to card", lambda: self.load(self.card)))
        return area

    def show_test(self, active):
        self.views.setCurrentIndex(int(active))
        self.controls.setVisible(not active)
        self.save_button.setVisible(not active)
        if active:
            self.export_button.setEnabled(True)
            self.export_button.setText("Export test cut")

    def select(self, index):
        if index >= 0:
            if ENTRIES[index] is SAMPLE:
                self.show_test(True)
                return
            chosen = sample(ENTRIES[index])
            colors = {} if self.keep_colors.isChecked() else dict(paper=chosen.paper, insert=chosen.insert)
            if colors and self.card.insert_stock == FOIL:
                colors["insert"] = self.card.insert
            self.apply(replace(self.card, design=chosen.design, **colors))

    def canvas(self):
        board, column = box(name="board", margins=(20, 20, 20, 21), gap=6)
        self.title = label("", "title")
        self.subtitle = label("", "muted")
        for text in (self.title, self.subtitle):
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            text.setWordWrap(True)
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
        self.legend = label("Solid   Cut      ·      Blue   Score   ", "caption")
        self.legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.legend.hide()
        column.addWidget(self.legend)
        self.light_bar, row = box(QHBoxLayout)
        self.light_bar.setMaximumWidth(420)
        self.light_bar.setMinimumWidth(240)
        self.light_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row.addWidget(label("Foil light"))
        self.light = slider("Move the reflection on the foil", 0, self.adjust_light)
        self.light.setValue(50)
        row.addWidget(self.light, 1)
        row.addWidget(button("Center", lambda: self.light.setValue(50), style="text"))
        column.addWidget(self.light_bar, 0, Qt.AlignmentFlag.AlignHCenter)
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

    def adjust_grain(self):
        self.preview.grain = self.grain.value()/100
        self.preview.update()

    def adjust_light(self):
        self.preview.light = self.light.value()/100
        self.preview.update()

    def show_reverse(self, index):
        self.preview.white_reverse = bool(index)
        self.preview.update()

    def open_card(self, value):
        self.preview.opening = value
        self.preview.update()

    def inspector(self):
        area = resizable_scroll_area(framed=False)
        area.setFixedWidth(320)
        tools, column = box(name="tools", margins=(20, 20, 20, 20), gap=9)
        area.setWidget(tools)
        heading, row = box(QHBoxLayout)
        row.addWidget(label("Customize", "heading"))
        row.addStretch()
        row.addWidget(button("Reset", self.reset, style="text"))
        column.addWidget(heading)
        self.size = combo("Finished size", [f"{key}    {w:g} × {h:g} in" if key != "5 × 7" else "5 × 7 in"
                                            for key, (w, h) in SIZES.items()], self.edit)
        self.sheet = combo("Card sheet", SHEETS, self.edit)

        self.pack = combo("Insert paper", [f"{key} · {size.split(' · ')[-1]}" if size else "Other · match card sheet"
                                           for key, size in INSERT_STOCKS.items()], self.change_pack)
        self.fold = combo("Fold", ["Single fold", "Tri-fold"], self.edit)
        self.inner_options = sorted(TEMPLATES, key=lambda entry: entry["title"])
        self.inner = combo("Inner panel design", [item["title"] for item in self.inner_options], self.edit)
        self.border = combo("Cut border", BORDERS, self.edit)
        self.font = combo("Lettering", FONTS, self.edit)
        self.mount = combo("Backing", ["Corner slots", "Tape or glue"], self.edit)
        for title, field in (("Finished card", self.size), ("Card sheet", self.sheet), ("Insert paper", self.pack)):
            column.addWidget(label(title))
            column.addWidget(field)
        self.fit = label("", "muted")
        self.fit.setWordWrap(True)
        column.addWidget(self.fit)
        pair, fields = box(QHBoxLayout)
        for title, field in (("Fold", self.fold), ("Backing", self.mount)):
            group, layout = box(gap=6)
            layout.addWidget(label(title))
            layout.addWidget(field)
            fields.addWidget(group)
        column.addWidget(pair)
        self.inner_label = label("Inner panel design")
        column.addWidget(self.inner_label)
        column.addWidget(self.inner)
        column.addWidget(label("Cut border"))
        column.addWidget(self.border)
        column.addSpacing(4)
        line(column)
        colors, row = box(QHBoxLayout, gap=4)
        row.addWidget(label("Paper colors", "section"))
        row.addStretch()
        self.keep_colors = QPushButton("Keep colors")
        self.keep_colors.setCheckable(True)
        self.keep_colors.setChecked(True)
        self.keep_colors.setToolTip("Keep this palette when choosing another design")
        row.addWidget(self.keep_colors)
        column.addWidget(colors)
        self.swatches = {}
        self.swatch_strip(column, "paper", SWATCHES, "Card")
        column.addWidget(label("Insert color · approximate"))
        self.strips = {}
        for stock, colors in PACKS.items():
            group, lines = box(gap=5)
            items = list(colors.items())
            for start in range(0, len(items), 10):
                self.swatch_strip(lines, "insert", dict(items[start:start+10]))
            self.strips[stock] = group
            column.addWidget(group)
        palette, row = box(QHBoxLayout, gap=4)
        self.stock = combo("Insert cardstock", [])
        self.stock.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.stock.setToolTip("Approximate swatches. Use + to match your own paper.")
        self.stock.activated.connect(self.choose_stock)
        row.addWidget(self.stock, 1)
        custom = button("+", lambda: self.color("insert", None))
        custom.setToolTip("Match a custom insert color")
        row.addWidget(custom)
        self.favorite = button("☆", self.toggle_paper)
        self.favorite.setAccessibleName("Save or remove this insert color in My papers")
        row.addWidget(self.favorite)
        column.addWidget(palette)
        self.grain_bar, row = box(QHBoxLayout)
        row.addWidget(label("Foil texture"))
        self.grain = slider("Foil texture", 0, self.adjust_grain)
        self.grain.setToolTip("Smooth to strongly textured · Preview only")
        self.grain.setValue(70)
        row.addWidget(self.grain, 1)
        column.addWidget(self.grain_bar)
        self.reverse = combo("Foil reverse in preview", ["Back · matching foil", "Back · matte white"], self.show_reverse)
        self.reverse.setToolTip("Choose the reverse of your foil for preview only")
        column.addWidget(self.reverse)
        column.addWidget(label("Design version"))
        versions, row = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        self.versions = QButtonGroup(self)
        for index, version in enumerate(VARIANTS):
            pick = button(version, self.edit, style="switch")
            pick.setCheckable(True)
            pick.setAccessibleName(version + " version")
            pick.setToolTip("Use this version for the front and any inner design")
            self.versions.addButton(pick, index)
            row.addWidget(pick, 1)
        column.addWidget(versions)
        scale, row = box(QHBoxLayout)
        row.addWidget(label("Design size"))
        row.addStretch()
        self.scale_value = label("", "muted")
        row.addWidget(self.scale_value)
        column.addWidget(scale)
        self.scale = slider("Design size", 60, self.edit)
        column.addWidget(self.scale)
        line(column)
        self.details = label("", "muted")
        self.details.setWordWrap(True)
        column.addWidget(self.details)
        options, row = box(QHBoxLayout)
        row.addWidget(label("Copies per card"))
        self.copies = QSpinBox()
        self.copies.setAccessibleName("Copies per card")
        self.copies.setRange(1, 100)
        self.copies.valueChanged.connect(self.edit)
        row.addWidget(self.copies)
        column.addWidget(options)
        self.pairs = combo("Insert quantity", ["In pairs · keep a spare", "Exact quantity",
                                                "Fill sheet · 4 per color"], self.edit)
        column.addWidget(self.pairs)
        self.quantity = label("", "muted")
        self.quantity.setWordWrap(True)
        column.addWidget(self.quantity)
        line(column)
        self.crease = combo("Fold lines", ["Crease by hand", "Use scoring tool"], self.edit)
        column.addWidget(self.crease)
        column.addWidget(label("Front stencil", "section"))
        self.greeting = QLineEdit()
        self.greeting.setAccessibleName("Front stencil greeting")
        self.greeting.setClearButtonEnabled(True)
        self.greeting.setMaxLength(40)
        self.greeting.setPlaceholderText("Optional · e.g. Joyeux Noël")
        self.greeting.textChanged.connect(self.edit)
        column.addWidget(self.greeting)
        column.addWidget(self.font)
        self.stencil_hint = label("", "muted")
        self.stencil_hint.setWordWrap(True)
        column.addWidget(self.stencil_hint)
        inside, row = box(QHBoxLayout)
        row.addWidget(label("Inside message", "section"))
        row.addStretch()
        row.addWidget(button("View inside", self.view_inside, style="text"))
        column.addWidget(inside)
        tip = label("Left blank for handwriting. No printer needed.", "muted")
        tip.setWordWrap(True)
        column.addWidget(tip)
        column.addStretch()
        return area

    def swatch_strip(self, column, key, colors, title=""):
        strip, row = box(QHBoxLayout, gap=5)
        if title:
            row.addWidget(label(title))
            row.addStretch()
            colors = {**colors, "Custom": None}
        for name, color in colors.items():
            pick = button("" if color else "+", lambda checked, c=color: self.color(key, c))
            pick.setFixedSize(20, 20)
            pick.setToolTip(f"{title or 'Insert'} · {name}")
            pick.setAccessibleName(pick.toolTip())
            self.swatches[key, color] = pick
            row.addWidget(pick)
        if not title:
            row.addStretch()
        column.addWidget(strip)

    def change_pack(self):
        stock = list(INSERT_STOCKS)[self.pack.currentIndex()]
        colors = PACKS.get(stock)
        value = self.card.insert
        if colors and value not in colors.values():
            value = next(iter(colors.values()))
        self.card = replace(self.card, insert_stock=stock, insert=value,
                            four_inserts=self.card.four_inserts and stock == FOIL)
        self.rebuild_stock()
        self.refresh()

    def rebuild_stock(self):
        self.stock.clear()
        favorites = self.papers.favorites(self.card.insert_stock)
        entries = [("My papers", {color: color for color in favorites})] if favorites else []
        stock = self.card.insert_stock
        packs = [("", PACKS[stock])] if stock in PACKS else CRICUT.items()
        for group, colors in [*entries, *packs]:
            if self.stock.count():
                self.stock.insertSeparator(self.stock.count())
            for name, value in colors.items():
                square = QPixmap(18, 18)
                square.fill(QColor(value))
                title = color_name(value) if group == "My papers" else name
                self.stock.addItem(QIcon(square), f"{group} · {title}" if group else title, value)
        self.stock.setPlaceholderText(self.card.insert)

    def choose_stock(self, index):
        if value := self.stock.itemData(index):
            self.color("insert", value)

    def toggle_paper(self):
        self.papers.toggle(self.card.insert_stock, self.card.insert)
        self.rebuild_stock()
        self.refresh()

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
        self.show_test(False)
        self.card = card
        self.rebuild_stock()
        for field, index in ((self.size, list(SIZES).index(card.size)),
                             (self.sheet, list(SHEETS).index(card.sheet)),
                             (self.pack, list(INSERT_STOCKS).index(card.insert_stock)),
                             (self.fold, int(card.trifold)), (self.mount, int(not card.slots)),
                             (self.border, BORDERS.index(card.border)),
                             (self.crease, int(card.score)),
                             (self.pairs, 2 if card.four_inserts else int(not card.pair_inserts)),
                             (self.inner, next(i for i, t in enumerate(self.inner_options)
                                               if t["id"] == card.flap_design)),
                             (self.font, FONTS.index(card.font))):
            with QSignalBlocker(field):
                field.setCurrentIndex(index)
        self.versions.button(VARIANTS.index(card.variant)).setChecked(True)
        with QSignalBlocker(self.greeting):
            self.greeting.setText(card.greeting)
        with QSignalBlocker(self.copies):
            self.copies.setValue(card.copies)
        with QSignalBlocker(self.scale):
            self.scale.setValue(card.scale)
        self.opening.setValue(0)
        self.refresh()

    def edit(self):
        self.card = replace(self.card, size=list(SIZES)[self.size.currentIndex()],
                            sheet=list(SHEETS)[self.sheet.currentIndex()], trifold=bool(self.fold.currentIndex()),
                            slots=not self.mount.currentIndex(), scale=self.scale.value(),
                            flap_design=self.inner_options[self.inner.currentIndex()]["id"],
                            border=self.border.currentText(), font=self.font.currentText(),
                            greeting=self.greeting.text(), variant=VARIANTS[self.versions.checkedId()],
                            copies=self.copies.value(), pair_inserts=self.pairs.currentIndex() != 1,
                            four_inserts=self.pairs.currentIndex() == 2,
                            score=bool(self.crease.currentIndex()))
        self.refresh()

    def refresh(self):
        card = self.card
        self.inner_label.setVisible(card.trifold)
        self.inner.setVisible(card.trifold)
        self.sheet.setToolTip(stock_label(card.front_stock))
        self.pack.setToolTip(stock_label(card.insert_stock))
        with QSignalBlocker(self.sheet):
            self.sheet.setItemText(list(SHEETS).index(LETTER), "White Dove · 8.5 × 11 in"
                                   if card.paper == "#ffffff" else LETTER)
        self.stock.setPlaceholderText(card.insert)
        self.stock.setCurrentIndex(self.stock.findData(card.insert))
        for stock, group in self.strips.items():
            group.setVisible(stock == card.insert_stock)
        saved = card.insert in self.papers.favorites(card.insert_stock)
        self.favorite.setText("★" if saved else "☆")
        self.favorite.setToolTip("Remove from My papers" if saved else "Save insert to My papers")
        self.export_button.setText(f"Export {card.quantity} cards" if card.quantity > 1 else "Export files")
        self.reverse.setVisible(card.insert_stock == FOIL)
        self.grain_bar.setVisible(card.insert_stock == FOIL)
        self.light_bar.setVisible(card.insert_stock == FOIL and not self.preview.flat)
        self.pairs.setVisible(card.insert_stock == FOIL and not card.trifold)
        self.pairs.model().item(2).setEnabled(card.can_cut_four)
        with QSignalBlocker(self.pairs):
            self.pairs.setCurrentIndex(2 if card.four_inserts and card.can_cut_four
                                       else int(not card.pair_inserts))
        totals = f"{card.quantity} card" + ("s" if card.quantity > 1 else "")
        totals += f" · {card.insert_count} insert" + ("s" if card.insert_count > 1 else "")
        if card.spare:
            totals += f" · {card.spares} spare" + ("s" if card.spares > 1 else "")
        self.quantity.setText(totals)
        design = pattern(card)
        self.details.setText("Fine details · Try the Test cut tile on scrap first." if design.fine else "")
        self.details.setVisible(design.fine)
        self.preview.card = card
        self.preview.update()
        if self.gallery.variant != card.variant:
            self.gallery.variant = card.variant
            self.gallery.viewport().update()
        self.title.setText(card.title)
        category = card.template["collection" if card.variant == "Complex" else "level"]
        self.subtitle.setText(f"{category}   ·   {self.size.currentText()}   ·   {design.openings} openings")
        self.scale_value.setText(f"{card.scale}%")
        for (key, color), pick in self.swatches.items():
            current = getattr(card, key)
            active = current == color or (not color and current not in SWATCHES.values())
            stroke = "2px solid #2b8166" if active else "1px solid #c8cfc9"
            fill = color or (current if active else "#ffffff")
            ink = "#ffffff" if QColor(fill).lightness() < 150 else "#153d32"
            pick.setText(("✓" if active else "") if color else "+")
            pick.setStyleSheet(f"QPushButton {{padding:0; min-height:0; border-radius:9px;"
                               f"background:{fill}; border:{stroke}; color:{ink};}}")
        w, h = card.blank
        hint = f"Flat  {w:.1f} × {h:.1f} mm"
        if not card.fits:
            hint += "\n" + card.fit_error
        elif card.insert_stock in PACKS:
            _, positions = next(layouts(card, True))
            count = len(positions)
            hint += f"  ·  {count} insert" + ("s" if count > 1 else "") + "/sheet"
        if card.fits:
            iw, ih = design.inserts[0]
            hint += f"\nInsert  {iw:.2f} × {ih:.2f} mm"
            if card.window_top:
                hint += "  ·  centered for 6 × 6"
        self.fit.setText(hint)
        self.fit.setStyleSheet("color:#61746d" if card.fits else "color:#ad3c30")
        error = design.front.error
        self.font.setVisible(bool(card.greeting.strip()))
        self.stencil_hint.setText(error or "Cut as capitals. Paper bridges keep letter centers attached.")
        self.stencil_hint.setStyleSheet("color:#ad3c30" if error else "")
        self.export_button.setEnabled(card.fits and not error)
        self.legend.setText("Solid   Cut" + ("   ·   Blue   Score" if card.score else "   ·   Blue   Hand fold"))
        note = card.fit_error
        if self.preview.flat and card.fits:
            pages = list(sheets(design))
            totals = {}
            for page in pages:
                totals[page.material] = totals.get(page.material, 0) + page.repeats
            note = "   ·   ".join(f"{count} {kind.lower()} sheet" + ("s" if count > 1 else "")
                                  for kind, count in totals.items())
        if not self.preview.flat:
            note = "Slide to open both folds" if card.trifold else "Slide to open the card"
        if card.insert == card.paper:
            note = "Choose contrasting papers to see the design."
        self.description.setText(error or note)

    def read_presets(self):
        try:
            return load_presets()
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.warning(self, "Cannot read presets", str(error))
            return None

    def save(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name", text=self.card.title)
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

    def pair_cards(self):
        saved = self.read_presets()
        if saved is not None:
            dialog = PairDialog(self.card, saved, self)
            dialog.exec()
            dialog.deleteLater()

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
        self.collection.setCurrentIndex(0)
        self.search.clear()
        self.level.setCurrentIndex(0)
        with QSignalBlocker(self.gallery):
            self.gallery.setCurrentRow(ENTRIES.index(card.template))
        self.gallery.scrollToItem(self.gallery.currentItem())
        self.apply(card)

    def export_files(self):
        folder = QFileDialog.getExistingDirectory(self, "Create a card folder in…")
        if not folder:
            return
        try:
            if self.views.currentIndex():
                target = export_sample(Path(folder))
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
                return
            target = export(self.card, Path(folder))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot export", str(error))
            return
        QMessageBox.information(self, "Card files ready",
                                f"Saved to {target}\n\nOpen Start here.html for illustrated steps. "
                                "Upload each SVG separately in Design Space. "
                                "The files already include the selected quantities per sheet.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))


class PairDialog(QDialog):
    """Make a Letter sheet without changing either preset or the open card."""
    def __init__(self, current, saved, parent):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.resize(884, 662)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        board, left = box(name="board", margins=(20, 22, 20, 20), gap=12)
        layout.addWidget(board, 1)
        switches, row = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        self.tabs = QButtonGroup(self)
        for i, text in enumerate(("White sheet", "Inserts")):
            pick = button(text, self.switch, style="switch")
            pick.setCheckable(True)
            self.tabs.addButton(pick, i)
            pick.setChecked(i == 0)
            row.addWidget(pick, 1)
        left.addWidget(switches)
        self.preview = PairPreview()
        left.addWidget(self.preview, 1)
        self.legend = label("", "muted")
        self.legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.legend)

        side, column = box(margins=(24, 24, 24, 20), gap=9)
        side.setFixedWidth(385)
        layout.addWidget(side)
        column.addWidget(label(TITLE, "title"))
        note = label("One white 8½ × 11 in sheet makes two single folds. Only the fronts are used. Saved presets stay unchanged.", "muted")
        note.setWordWrap(True)
        column.addWidget(note)
        self.sources = []
        self.notes = []
        for half in HALVES:
            column.addWidget(label(half + " card"))
            choice = combo(half + " card", [])
            choice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            choice.addItem("Current · " + current.title, current)
            for name in sorted(saved, key=str.casefold):
                choice.addItem("Preset · " + name, saved[name])
            choice.insertSeparator(choice.count())
            for template in sorted(TEMPLATES, key=lambda item: item["title"]):
                base = sample(template, current.variant)
                choice.addItem("Design · " + base.title, replace(base, insert=current.insert,
                                                                insert_stock=current.insert_stock))
            column.addWidget(choice)
            self.sources.append(choice)
            detail = label("", "muted")
            column.addWidget(detail)
            self.notes.append(detail)
        if len(saved) > 1:
            self.sources[0].setCurrentIndex(1)
        self.sources[1].setCurrentIndex(2 if len(saved) != 1 else 1)
        line(column)
        column.addWidget(label("Insert paper"))
        self.paper = combo("Shared insert paper", ["Use each card’s paper"])
        for name, color in PACKS[FOIL].items():
            self.paper.addItem("Primary Foil · " + name + " for both", color)
        column.addWidget(self.paper)
        self.fill = combo("Letter inserts", ["Fill Letter sheets · 4 per color", "Exact quantity"])
        column.addWidget(self.fill)
        self.fold = combo("Pair fold lines", ["Crease by hand · 1 mm fold marks", "Use scoring tool"])
        self.fold.setCurrentIndex(int(all(choice.currentData().score for choice in self.sources)))
        column.addWidget(self.fold)
        sets, row = box(QHBoxLayout)
        row.addWidget(label("White sheets"))
        row.addStretch()
        self.sets = QSpinBox()
        self.sets.setAccessibleName("White sheets")
        self.sets.setRange(1, 50)
        row.addWidget(self.sets)
        column.addWidget(sets)
        self.totals = label("", "section")
        column.addWidget(self.totals)
        self.hint = label("", "muted")
        self.hint.setWordWrap(True)
        column.addWidget(self.hint)
        column.addStretch()
        actions, row = box(QHBoxLayout)
        row.addWidget(button("Cancel", self.reject))
        self.submit = button("Export sheet", self.save_files, "export", "primary")
        row.addWidget(self.submit, 1)
        column.addWidget(actions)
        for choice in (*self.sources, self.paper, self.fill, self.fold):
            choice.currentIndexChanged.connect(self.refresh)
        self.sets.valueChanged.connect(self.refresh)
        self.refresh()

    def switch(self):
        self.preview.backing = self.tabs.checkedId() == 1
        self.legend.setText("Each layout shows one sheet" if self.preview.backing else
                            "Orange · Cut at 5½ in       Blue · Fold at 4¼ in")
        self.preview.update()

    def refresh(self):
        originals = [source.currentData() for source in self.sources]
        if color := self.paper.currentData():
            originals = [replace(c, insert_stock=FOIL, insert=color) for c in originals]
        self.job = LetterPair(*originals, self.sets.value(), not self.fill.currentIndex(),
                              bool(self.fold.currentIndex()))
        self.preview.job = self.job
        self.switch()
        self.fill.setVisible(any(c.can_cut_four for c in self.job.cards))
        messages = []
        for half, note, card in zip(HALVES, self.notes, self.job.cards):
            note.setText(f"{card.title}  ·  {card.insert_stock}  ·  {color_name(card.insert)}")
            if error := pattern(card).front.error:
                messages.append(f"{half} — {error}")
        pages = self.job.inserts()
        total = sum(page.pieces*page.repeats for page in pages)
        count = self.job.sets*2
        spare = total - count
        inserts = sum(page.repeats for page in pages)
        total_text = f"{count} cards  ·  {total} inserts"
        if spare:
            total_text += f"  ·  {spare} spare" + ("s" if spare > 1 else "")
        self.totals.setText(total_text)
        self.submit.setEnabled(not messages)
        note = f"{inserts} insert sheet" + ("s" if inserts > 1 else "")
        if len(pages) == 1 and pages[0].pieces == 4:
            note += " · 2 × 2 layout"
        elif all(page.pieces == 1 for page in pages):
            note += " · 1 insert per sheet"
        if any(pattern(c).fine for c in self.job.cards):
            note += "\nFine details · Test on scrap first."
        self.hint.setText("\n".join(messages) or note)
        self.hint.setStyleSheet("color:#ad3c30" if messages else "color:#61746d")

    def save_files(self):
        folder = QFileDialog.getExistingDirectory(self, "Create a two-card folder in…")
        if not folder:
            return
        try:
            target = export_pair(self.job, Path(folder))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot export", str(error))
            return
        self.accept()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target / "Start here.html")))
