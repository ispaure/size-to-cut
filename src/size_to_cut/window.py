"""The Christmas card workspace."""
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QFileDialog, QFrame,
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
from .preview import PairPreview, Preview, cover
from .letter import (HALVES, TITLE, LetterPair, SheetPreset, export_pair, instructions,
                     load_sheet_presets, write_sheet_presets)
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
    return divider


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


class CardTab(QPushButton):
    """Always-visible selectors with a thumbnail of the actual edited front."""
    def __init__(self, half):
        super().__init__()
        self.half = half
        self.card = None
        self.preset = ""
        self.setObjectName("cardTab")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)
        self.setFixedHeight(60)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(90)

    def set_card(self, card, error, preset):
        if self.card == card and self.preset == preset:
            return
        self.card = card
        self.preset = preset
        self.error = error
        self.setAccessibleName(f"{self.half} card · {card.title}")
        source = f"{preset} · " if preset else ""
        self.setToolTip(error or f"{source}{card.title} · {color_name(card.insert)} {card.insert_stock}")
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.card is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = 10
        if self.width() >= 140:
            painter.save()
            painter.translate(x, 8)
            painter.scale(44/self.card.height, 44/self.card.height)
            cover(painter, pattern(self.card).front, self.card)
            painter.restore()
            x += 45
        painter.setPen(QColor("#ad3c30" if self.error else "#145447"))
        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(x, 25, self.half + ("  !" if self.error else ""))
        font.setBold(False)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(QColor("#435b55"))
        title = painter.fontMetrics().elidedText(self.preset or self.card.title, Qt.TextElideMode.ElideRight,
                                                self.width()-x-9)
        painter.drawText(x, 43, title)
        painter.end()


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
        self.paired = False
        self.job = None
        self.sheet_name = ""
        self.half = 0
        self.single = self.card
        self.preset_names = ["", "", ""]
        self.foil_views = [(50, 70, 0)] * 3  # Top, bottom and single-card preview.
        self.letter_view = 1
        self.single_view = 0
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
        modes, choices = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        self.mode = QButtonGroup(self)
        self.single_button = button("Single card", self.change_mode, style="switch")
        self.pair_button = button("2 on Letter", self.change_mode, style="switch")
        self.pair_button.setToolTip("Edit two R20 cards on one 8½ × 11 in white sheet")
        for choice in (self.single_button, self.pair_button):
            choice.setCheckable(True)
            self.mode.addButton(choice)
            choices.addWidget(choice)
        self.single_button.setChecked(True)
        row.addWidget(modes)
        row.addStretch()
        self.presets = button("Presets", self.open_presets, "library")
        row.addWidget(self.presets)
        self.save_button = button("Save preset", lambda: self.save(sheet=self.paired), "save")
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
        elif self.paired:
            steps = instructions(self.job, self.job.inserts())
            QMessageBox.information(self, TITLE, "\n\n".join(f"{title}\n{body}" for title, body in steps))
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
        column.addWidget(button("Back to card", lambda: self.load(self.card, self.preset_names[self.draft])))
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
            self.preset_names[self.draft] = ""
            colors = {} if self.keep_colors.isChecked() else dict(paper=chosen.paper, insert=chosen.insert)
            if colors and self.card.insert_stock == FOIL:
                colors["insert"] = self.card.insert
            self.apply(replace(self.card, design=chosen.design, **colors))

    def canvas(self):
        board, column = box(name="board", margins=(20, 20, 20, 21), gap=6)
        self.tab_bar, tabs = box(QHBoxLayout, gap=8)
        self.tab_bar.setFixedHeight(60)
        self.halves = QButtonGroup(self)
        for i, name in enumerate(HALVES):
            tab = CardTab(name)
            self.halves.addButton(tab, i)
            tabs.addWidget(tab, 1)
        self.halves.idClicked.connect(self.change_half)
        self.swap = button("⇅", self.swap_cards, style="text")
        self.swap.setAccessibleName("Swap top and bottom cards")
        self.swap.setToolTip("Swap top and bottom cards")
        self.swap.setFixedWidth(30)
        tabs.insertWidget(1, self.swap)
        column.addWidget(self.tab_bar)
        self.title = label("", "title")
        self.subtitle = label("", "muted")
        for text in (self.title, self.subtitle):
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            text.setWordWrap(True)
            column.addWidget(text)
        switches, row = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        self.view_buttons = QButtonGroup(self)
        for i, name in enumerate(("3D preview", "Cut layout", "Inserts")):
            choice = button(name, lambda checked, view=i: self.switch(view), style="switch")
            choice.setCheckable(True)
            choice.setChecked(i == 0)
            self.view_buttons.addButton(choice, i)
            row.addWidget(choice)
        self.show_preview = self.view_buttons.button(0)
        self.view_buttons.button(2).hide()
        column.addSpacing(7)
        column.addWidget(switches, 0, Qt.AlignmentFlag.AlignHCenter)
        self.preview = Preview()
        column.addWidget(self.preview, 1)
        self.sheet_preview = PairPreview()
        self.sheet_preview.halfSelected.connect(self.change_half)
        self.sheet_preview.hide()
        column.addWidget(self.sheet_preview, 1)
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

    def switch(self, view):
        view = int(view)
        if self.paired:
            self.letter_view = view
        else:
            self.single_view = view
        self.view_buttons.button(view).setChecked(True)
        self.preview.flat = view != 0
        self.sheet_preview.backing = view == 2
        self.sheet_preview.setCursor(Qt.CursorShape.PointingHandCursor if view == 1 else Qt.CursorShape.ArrowCursor)
        self.sheet_preview.setVisible(self.paired and view != 0)
        self.preview.setVisible(not self.paired or view == 0)
        self.legend.setVisible(view == 1)
        self.fold_bar.setVisible(view == 0)
        self.refresh()

    def adjust_grain(self):
        self.preview.grain = self.grain.value()/100
        self.update_sheet_light()
        self.preview.update()

    def adjust_light(self):
        self.preview.light = self.light.value()/100
        self.update_sheet_light()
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
        self.shared, settings = box(name="shared", margins=(12, 10, 12, 12), gap=7)
        self.sheet_heading = label("Shared sheet", "section")
        settings.addWidget(self.sheet_heading)
        settings.addWidget(label("White Dove · Letter · 2 × R20", "muted"))
        batch, row = box(QHBoxLayout)
        row.addWidget(label("White sheets"))
        row.addStretch()
        self.sets = QSpinBox()
        self.sets.setRange(1, 50)
        self.sets.setAccessibleName("White sheets")
        self.sets.valueChanged.connect(self.change_sheet)
        row.addWidget(self.sets)
        settings.addWidget(batch)
        self.sheet_fold = combo("Shared fold lines", ["Crease by hand", "Use scoring tool"], self.change_sheet)
        settings.addWidget(self.sheet_fold)
        settings.addWidget(label("Insert packing"))
        self.fill = combo("Insert packing", ["4 per Letter sheet", "Exact quantity"], self.change_sheet)
        self.fill.setToolTip("Fill each Letter sheet with four matching inserts, or cut only what you need.")
        settings.addWidget(self.fill)
        self.totals = label("")
        self.totals.setWordWrap(True)
        settings.addWidget(self.totals)
        self.sheet_hint = label("", "muted")
        self.sheet_hint.setWordWrap(True)
        settings.addWidget(self.sheet_hint)
        column.addWidget(self.shared)
        heading, row = box(QHBoxLayout)
        self.edit_heading = label("Customize", "heading")
        row.addWidget(self.edit_heading)
        row.addStretch()
        self.save_card = button("Save card", self.save, style="text")
        row.addWidget(self.save_card)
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
        self.single_size, dimensions = box(gap=9)
        for title, field in (("Finished card", self.size), ("Card sheet", self.sheet)):
            dimensions.addWidget(label(title))
            dimensions.addWidget(field)
        column.addWidget(self.single_size)
        self.inspector_layout = column
        self.paper_heading, row = box(QHBoxLayout)
        row.addWidget(label("Insert paper"))
        row.addStretch()
        self.match = button("Use for both", self.match_inserts, style="text")
        self.match.setToolTip("Copy only this insert paper and color to the other card")
        row.addWidget(self.match)
        column.addWidget(self.paper_heading)
        column.addWidget(self.pack)
        self.fit = label("", "muted")
        self.fit.setWordWrap(True)
        column.addWidget(self.fit)
        pair, fields = box(QHBoxLayout)
        for title, field in (("Fold", self.fold), ("Backing", self.mount)):
            group, layout = box(gap=6)
            layout.addWidget(label(title))
            layout.addWidget(field)
            fields.addWidget(group)
            if field is self.fold:
                self.fold_group = group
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
        self.card_colors = self.swatch_strip(column, "paper", SWATCHES, "Card")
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
        self.version_controls, detail = box(gap=8)
        detail.addWidget(label("Design version"))
        versions, row = box(QHBoxLayout, "switches", (3, 3, 3, 3), 2)
        self.versions = QButtonGroup(self)
        for index, version in enumerate(VARIANTS):
            pick = button(version, self.edit, style="switch")
            pick.setCheckable(True)
            pick.setAccessibleName(version + " version")
            pick.setToolTip("Use this version for the front and any inner design")
            self.versions.addButton(pick, index)
            row.addWidget(pick, 1)
        detail.addWidget(versions)
        scale, row = box(QHBoxLayout)
        row.addWidget(label("Design size"))
        row.addStretch()
        self.scale_value = label("", "muted")
        row.addWidget(self.scale_value)
        detail.addWidget(scale)
        self.scale = slider("Design size", 60, self.edit)
        detail.addWidget(self.scale)
        column.addWidget(self.version_controls)
        self.version_anchor = line(column)
        self.details = label("", "muted")
        self.details.setWordWrap(True)
        column.addWidget(self.details)
        self.single_batch, batch = box(gap=9)
        options, row = box(QHBoxLayout)
        row.addWidget(label("Copies per card"))
        self.copies = QSpinBox()
        self.copies.setAccessibleName("Copies per card")
        self.copies.setRange(1, 100)
        self.copies.valueChanged.connect(self.edit)
        row.addWidget(self.copies)
        batch.addWidget(options)
        self.pairs = combo("Insert quantity", ["In pairs · keep a spare", "Exact quantity",
                                                "Fill sheet · 4 per color"], self.edit)
        batch.addWidget(self.pairs)
        self.quantity = label("", "muted")
        self.quantity.setWordWrap(True)
        batch.addWidget(self.quantity)
        line(batch)
        self.crease = combo("Fold lines", ["Crease by hand", "Use scoring tool"], self.edit)
        batch.addWidget(self.crease)
        column.addWidget(self.single_batch)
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
        return strip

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
        self.preset_names[self.draft] = ""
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
        if self.paired:
            # Presets supply a front. The sheet owns paper, scoring and quantities.
            card = self.job.with_card(self.half, card).cards[self.half]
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
        self.shared.setVisible(self.paired)
        self.save_card.setVisible(self.paired)
        self.tab_bar.setVisible(self.paired)
        self.match.setVisible(self.paired)
        for widget in (self.single_size, self.fold_group, self.card_colors, self.single_batch,
                       self.fit, self.title):
            widget.setVisible(not self.paired)
        self.edit_heading.setText(f"{HALVES[self.half]} card" if self.paired else "Customize")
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
        self.light_bar.setVisible(card.insert_stock == FOIL and
                                  (not self.preview.flat or (self.paired and self.letter_view == 1)))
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
            style = (f"QPushButton {{padding:0; min-height:0; border-radius:9px;"
                     f"background:{fill}; border:{stroke}; color:{ink};}}")
            if pick.styleSheet() != style:
                pick.setStyleSheet(style)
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
        if self.paired:
            self.refresh_letter()

    def read_presets(self, *, sheet=False):
        try:
            return load_sheet_presets() if sheet else load_presets()
        except (OSError, TypeError, ValueError) as error:
            kind = "sheet" if sheet else "card"
            QMessageBox.warning(self, f"Cannot read {kind} presets", str(error))
            return None

    def sheet_snapshot(self):
        self.remember_view()
        top, bottom = self.job.cards
        job = replace(self.job, top=top, bottom=bottom)
        return SheetPreset(job, tuple(self.preset_names[:2]), tuple(self.foil_views[:2]),
                           self.half, self.letter_view, self.opening.value(), self.keep_colors.isChecked())

    def save(self, *, sheet=False):
        if sheet:
            title = "Save both cards and sheet settings"
            default = self.sheet_name or " + ".join(c.template["title"] for c in self.job.cards)
        else:
            title = f"Save {HALVES[self.half].lower()} card" if self.paired else "Save preset"
            default = self.preset_names[self.draft] or self.card.title
        name, ok = QInputDialog.getText(self, title, "Preset name", text=default)
        name = name.strip()
        if not ok or not name:
            return
        saved = self.read_presets(sheet=sheet)
        if saved is None:
            return
        kind = "sheet" if sheet else "card"
        if name in saved and QMessageBox.question(
                self, f"Replace {kind} preset?", name) != QMessageBox.StandardButton.Yes:
            return
        try:
            if sheet:
                saved[name] = self.sheet_snapshot()
                write_sheet_presets(saved)
                self.sheet_name = name
            else:
                saved[name] = self.card
                write_presets(saved)
                self.preset_names[self.draft] = name
        except OSError as error:
            QMessageBox.warning(self, "Cannot save preset", str(error))
            return
        if self.paired:
            self.refresh_letter()
        if self.export_button.isEnabled():
            self.description.setText("Sheet preset saved" if sheet else "Card preset saved")

    @property
    def draft(self):
        return self.half if self.paired else 2

    def change_mode(self):
        if self.pair_button.isChecked() == self.paired:
            return
        self.remember_view()
        self.paired = self.pair_button.isChecked()
        if self.paired:
            self.single = self.card
            if self.job is None:
                self.job = LetterPair(self.card, self.card, score=self.card.score)
                self.foil_views[0:2] = [self.foil_views[2]] * 2
                self.preset_names[:2] = [self.preset_names[2]] * 2
                with QSignalBlocker(self.sheet_fold):
                    self.sheet_fold.setCurrentIndex(int(self.job.score))
        self.view_buttons.button(1).setText("Sheet" if self.paired else "Cut layout")
        self.view_buttons.button(2).setVisible(self.paired)
        self.show_preview.setText("3D card" if self.paired else "3D preview")
        self.presets.setText("Load preset" if self.paired else "Presets")
        self.presets.setToolTip("")
        self.save_button.setText("Save sheet" if self.paired else "Save preset")
        self.save_button.setToolTip("Save both cards and all sheet settings" if self.paired else "")
        self.description.setStyleSheet("")
        anchor = self.paper_heading if self.paired else self.version_anchor
        self.inspector_layout.removeWidget(self.version_controls)
        self.inspector_layout.insertWidget(self.inspector_layout.indexOf(anchor), self.version_controls)
        self.restore_card()
        self.switch(self.letter_view if self.paired else self.single_view)
        self.controls.verticalScrollBar().setValue(0)

    def remember_view(self):
        self.foil_views[self.draft] = (
            self.light.value(), self.grain.value(), self.reverse.currentIndex())

    def update_sheet_light(self):
        if self.paired:
            self.remember_view()
            self.sheet_preview.lighting = self.foil_views[:2]
            self.sheet_preview.update()

    def restore_card(self):
        card = self.job.cards[self.half] if self.paired else self.single
        light, grain, reverse = self.foil_views[self.draft]
        with QSignalBlocker(self.light), QSignalBlocker(self.grain):
            self.light.setValue(light)
            self.grain.setValue(grain)
        self.preview.light, self.preview.grain = light/100, grain/100
        self.reverse.setCurrentIndex(reverse)
        self.update_sheet_light()
        row = ENTRIES.index(card.template)
        with QSignalBlocker(self.gallery):
            self.gallery.setCurrentRow(row)
        if not self.gallery.isRowHidden(row):
            self.gallery.scrollToItem(self.gallery.currentItem())
        self.apply(card)

    def change_half(self, index):
        if self.paired and self.half != index:
            self.remember_view()
            self.half = index
            self.restore_card()

    def swap_cards(self):
        self.remember_view()
        self.job = replace(self.job, top=self.job.bottom, bottom=self.job.top)
        self.foil_views[0], self.foil_views[1] = self.foil_views[1], self.foil_views[0]
        self.preset_names[0], self.preset_names[1] = self.preset_names[1], self.preset_names[0]
        self.half = 1-self.half
        self.restore_card()

    def match_inserts(self):
        other = 1-self.half
        card = replace(self.job.cards[other], insert_stock=self.card.insert_stock, insert=self.card.insert)
        self.job = self.job.with_card(other, card)
        self.refresh_letter()

    def change_sheet(self):
        if not self.paired:
            return
        self.job = replace(self.job, sets=self.sets.value(), fill=self.fill.currentIndex() == 0,
                           score=bool(self.sheet_fold.currentIndex()))
        self.card = replace(self.card, score=self.job.score)
        with QSignalBlocker(self.crease):
            self.crease.setCurrentIndex(int(self.job.score))
        self.refresh()

    def refresh_letter(self):
        self.job = self.job.with_card(self.half, self.card)
        cards = self.job.cards
        self.halves.button(self.half).setChecked(True)
        self.presets.setToolTip(f"Load a whole sheet or just the {HALVES[self.half].lower()} card")
        self.save_card.setToolTip(f"Save only the {HALVES[self.half].lower()} card")
        title = f"Sheet · {self.sheet_name}" if self.sheet_name else "Shared sheet"
        self.sheet_heading.setToolTip(title)
        self.sheet_heading.setText(self.sheet_heading.fontMetrics().elidedText(
            title, Qt.TextElideMode.ElideRight, 240))
        self.sheet_preview.job = self.job
        self.sheet_preview.active = self.half
        self.sheet_preview.update()
        errors = []
        for i, card in enumerate(cards):
            error = pattern(card).front.error
            self.halves.button(i).set_card(card, error, self.preset_names[i])
            if error:
                errors.append(f"{HALVES[i]} card — {error}")
        self.export_button.setEnabled(not errors)
        self.export_button.setText(f"Export {2*self.job.sets} cards")
        different = len({(c.insert_stock, c.insert.lower()) for c in cards}) > 1
        self.match.setEnabled(different)
        self.match.setText("Use for both" if different else "Same on both")
        pages = self.job.inserts()
        total = sum(page.pieces*page.repeats for page in pages)
        spare = total - 2*self.job.sets
        count = sum(page.repeats for page in pages)
        large = any(card.can_cut_four for card in cards)
        self.fill.setEnabled(large)
        with QSignalBlocker(self.fill):
            self.fill.setItemText(0, "4 per Letter sheet" if large else "1 per 6 × 6 sheet")
            self.fill.setCurrentIndex(0 if self.job.fill or not large else 1)
        totals = f"{2*self.job.sets} cards  ·  {total} inserts"
        if spare:
            totals += f"  ·  {spare} spare" + ("s" if spare > 1 else "")
        self.totals.setText(totals)
        stock = f"{count} insert sheet" + ("s" if count != 1 else "")
        if large and self.job.fill:
            stock += " · 4 per color" if all(c.can_cut_four for c in cards) else " · 4 on Letter, 1 on 6 × 6"
        elif not large:
            stock += " · Letter fits 4 per sheet"
        self.sheet_hint.setText(stock)
        self.legend.setText("Orange · Cut at 5½ in     Blue · " + ("Score" if self.job.score else "Fold") + " at 4¼ in")
        self.legend.setWordWrap(True)
        self.subtitle.setText(f"{HALVES[self.half]}  ·  {self.card.title}  ·  {pattern(self.card).openings} openings")
        if self.letter_view == 1:
            note = "Click either half to edit it. Colors show the inserts."
        elif self.letter_view == 2:
            note = stock
        else:
            note = "Slide to open the selected card"
        if self.letter_view != 2 and self.card.insert.lower() == self.card.paper.lower():
            note = "Choose a contrasting insert to see the design."
        self.description.setText(errors[0] if errors else note)
        self.description.setStyleSheet("color:#ad3c30" if errors else "")

    def open_presets(self):
        cards = self.read_presets()
        sheets = self.read_presets(sheet=True)
        if not cards and not sheets:
            if cards is not None and sheets is not None:
                QMessageBox.information(self, "Presets", "Save a card or a whole Letter sheet to load it here.")
            return
        menu = QMenu(self)
        sheet_actions = {}
        if sheets:
            # Some native Qt styles hide section titles. Always distinguish the two libraries.
            menu.addAction("2 on Letter · both cards and settings").setEnabled(False)
            for name in sorted(sheets, key=str.casefold):
                action = menu.addAction(name.replace("&", "&&"))
                sheet_actions[action] = name
        if cards:
            target = f"Load into {HALVES[self.half].lower()} card" if self.paired else "Single cards"
            if sheets:
                menu.addSeparator()
            menu.addAction(target).setEnabled(False)
            for name in sorted(cards, key=str.casefold):
                menu.addAction(name.replace("&", "&&")).setData(name)
        action = menu.exec(self.presets.mapToGlobal(self.presets.rect().bottomLeft()))
        if action in sheet_actions:
            name = sheet_actions[action]
            self.load_sheet(sheets[name], name)
        elif action and cards and action.data() in cards:
            self.load(cards[action.data()], action.data())
        menu.deleteLater()

    def clear_filters(self):
        self.collection.setCurrentIndex(0)
        self.search.clear()
        self.level.setCurrentIndex(0)

    def load_sheet(self, preset, name):
        self.clear_filters()
        self.sheet_name = name
        self.job = preset.job
        self.half = preset.half
        self.letter_view = preset.view
        self.keep_colors.setChecked(preset.keep_colors)
        self.foil_views[:2] = preset.lighting
        self.preset_names[:2] = preset.names
        # Avoid rebuilding a partially restored job via change_sheet().
        with QSignalBlocker(self.sets), QSignalBlocker(self.sheet_fold):
            self.sets.setValue(self.job.sets)
            self.sheet_fold.setCurrentIndex(int(self.job.score))
        if self.paired:
            self.restore_card()
            self.switch(self.letter_view)
        else:
            self.pair_button.setChecked(True)
            self.change_mode()
        self.opening.setValue(preset.opening)
        self.controls.verticalScrollBar().setValue(0)

    def load(self, card, name=""):
        self.preset_names[self.draft] = name
        self.clear_filters()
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
            if self.paired:
                target = export_pair(self.job, Path(folder))
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(target / "Start here.html")))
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
