import sys
import os
from datetime import datetime
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QPushButton, QFrame, QStackedWidget, QFileDialog, 
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QGridLayout, QScrollArea, QGraphicsDropShadowEffect, QLineEdit,
    QComboBox, QCheckBox, QAbstractItemView, QInputDialog
)
from PySide6.QtCore import (
    Qt, QSize, Property, QPropertyAnimation, QEasingCurve, 
    QBuffer, QIODevice, QMimeData
)
from PySide6.QtGui import QFont, QColor, QIcon, QPalette, QImage, QPixmap, QDrag

import fitz  # Still using PyMuPDF for some metadata/info
from pdf_operations import (
    merge_pdfs, split_pdf, extract_pages, 
    compress_pdf, rotate_pdf, images_to_pdf,
    delete_pages, organize_pdf, flatten_pdf
)

# --- Styling & Constants ---
COLORS = {
    "sidebar_bg": "#1e1e2e",
    "main_bg": "#f8f9fa",
    "card_bg": "#ffffff",
    "accent": "#4a90e2",
    "accent_hover": "#357abd",
    "text_primary": "#2d3436",
    "text_muted": "#636e72",
    "border": "#dfe6e9",
    "danger": "#e74c3c"
}

STYLE_SHEET = f"""
QMainWindow {{
    background-color: {COLORS["main_bg"]};
}}

#Sidebar {{
    background-color: {COLORS["sidebar_bg"]};
    border: none;
}}

#ContentArea {{
    background-color: {COLORS["main_bg"]};
}}

QPushButton#SidebarBtn {{
    background-color: transparent;
    color: #cdd6f4;
    border: none;
    padding: 12px 20px;
    text-align: left;
    font-size: 14px;
    font-weight: bold;
    border-radius: 8px;
    margin: 2px 0px;
}}

QPushButton#SidebarBtn:hover {{
    background-color: #313244;
    color: white;
}}

QPushButton#SidebarBtn[active="true"] {{
    background-color: {COLORS["accent"]};
    color: white;
}}

QFrame#Card {{
    background-color: {COLORS["card_bg"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 15px;
}}

QFrame#Card:hover {{
    border: 1px solid {COLORS["accent"]};
}}

QPushButton#PrimaryBtn {{
    background-color: {COLORS["accent"]};
    color: white;
    border: none;
    padding: 10px 20px;
    font-weight: bold;
    border-radius: 8px;
    font-size: 14px;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: {COLORS["accent_hover"]};
}}

QPushButton#SecondaryBtn {{
    background-color: transparent;
    color: {COLORS["text_primary"]};
    border: 1px solid {COLORS["border"]};
    padding: 8px 15px;
    border-radius: 8px;
}}

QPushButton#SecondaryBtn:hover {{
    background-color: #f1f2f6;
}}

QLineEdit, QComboBox {{
    background-color: white;
    border: 1px solid {COLORS["border"]};
    padding: 8px;
    border-radius: 6px;
    font-size: 13px;
}}

QTableWidget {{
    background-color: white;
    border: 1px solid {COLORS["border"]};
    border-radius: 8px;
    gridline-color: {COLORS["border"]};
}}

QHeaderView::section {{
    background-color: #f1f2f6;
    padding: 8px;
    border: none;
    font-weight: bold;
    color: {COLORS["text_primary"]};
}}
"""

class PageThumbnail(QFrame):
    # ... previous implementation ...
    def __init__(self, page_index, pixmap):
        super().__init__()
        self.page_index = page_index
        self.current_rotation = 0
        self.setFixedSize(160, 220)
        self.setStyleSheet(f"""
            QFrame {{
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
                background-color: white;
            }}
            QFrame:hover {{
                border: 1px solid {COLORS['accent']};
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # Checkbox at top
        self.checkbox = QCheckBox(f"Page {page_index + 1}")
        self.checkbox.setStyleSheet("font-size: 12px; font-weight: bold;")
        layout.addWidget(self.checkbox)
        
        # Image
        self.img_label = QLabel()
        self.img_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.img_label)
        
        # Rotation info
        self.info_label = QLabel("0°")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px;")
        layout.addWidget(self.info_label)

        self.set_pixmap(pixmap)

    def set_pixmap(self, pixmap):
        self.original_pixmap = pixmap
        self.update_display()

    def rotate(self, angle=90):
        self.current_rotation = (self.current_rotation + angle) % 360
        self.update_display()

    def update_display(self):
        from PySide6.QtGui import QTransform
        t = QTransform().rotate(self.current_rotation)
        rotated = self.original_pixmap.transformed(t, Qt.SmoothTransformation)
        scaled = rotated.scaled(140, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img_label.setPixmap(scaled)
        self.info_label.setText(f"{self.current_rotation}°")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.rotate()
        super().mousePressEvent(event)

class OrganizeThumbnail(QFrame):
    def __init__(self, source_path, page_index, pixmap, delete_callback):
        super().__init__()
        self.source_path = source_path # None for blank
        self.page_index = page_index
        self.pixmap = pixmap
        self.setFixedSize(160, 220)
        self.setStyleSheet(f"QFrame {{ border: 1px solid {COLORS['border']}; border-radius: 8px; background-color: white; }}")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Header (Source info + Delete)
        header = QHBoxLayout()
        name = os.path.basename(source_path) if source_path else "Blank"
        # Truncate long names
        if len(name) > 12: name = name[:10] + ".."
        
        lbl_info = QLabel(f"{name} | P{page_index+1}" if source_path else "Blank")
        lbl_info.setStyleSheet("font-size: 10px; font-weight: bold;")
        header.addWidget(lbl_info)
        
        header.addStretch()
        
        btn_del = QPushButton("✕")
        btn_del.setFixedSize(20, 20)
        btn_del.setStyleSheet(f"background: #ff7675; color: white; border-radius: 4px; font-size: 10px; font-weight: bold;")
        btn_del.clicked.connect(lambda: delete_callback(self))
        header.addWidget(btn_del)
        layout.addLayout(header)
        
        # Image
        self.img_label = QLabel()
        self.img_label.setAlignment(Qt.AlignCenter)
        scaled = pixmap.scaled(140, 170, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img_label.setPixmap(scaled)
        layout.addWidget(self.img_label)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            drag = QDrag(self)
            mime_data = QMimeData()
            # Store the object's reference or ID
            mime_data.setText(str(id(self)))
            drag.setMimeData(mime_data)
            
            # Create a semi-transparent preview of the thumbnail
            pixmap = self.grab()
            drag.setPixmap(pixmap)
            drag.setHotSpot(event.position().toPoint())
            
            drag.exec(Qt.MoveAction)
        super().mousePressEvent(event)

class DropZone(QWidget):
    def __init__(self, parent_window):
        super().__init__()
        self.parent_window = parent_window
        self.setAcceptDrops(True)
        self.layout = QGridLayout(self)
        self.layout.setSpacing(15)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        obj_id = int(event.mimeData().text())
        source_item = None
        for item in self.parent_window.org_items:
            if id(item) == obj_id:
                source_item = item
                break
        
        if source_item:
            # Find the index of the drop position
            pos = event.position().toPoint()
            target_idx = -1
            
            # Simple heuristic: find which item is closest to the drop point
            best_dist = 999999
            for i, item in enumerate(self.parent_window.org_items):
                center = item.geometry().center()
                dist = (center - pos).manhattanLength()
                if dist < best_dist:
                    best_dist = dist
                    target_idx = i
            
            if target_idx != -1:
                # Reorder the list
                self.parent_window.org_items.remove(source_item)
                self.parent_window.org_items.insert(target_idx, source_item)
                self.parent_window.update_organize_grid()
                event.acceptProposedAction()

class Card(QFrame):
    def __init__(self, icon, title, description, callback):
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.PointingHandCursor)
        self.callback = callback
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size: 32px;")
        layout.addWidget(icon_lbl)
        
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {COLORS['text_primary']};")
        layout.addWidget(title_lbl)
        
        desc_lbl = QLabel(description)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 13px;")
        layout.addWidget(desc_lbl)
        
        layout.addStretch()
        
        btn = QPushButton("Launch Tool")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(callback)
        layout.addWidget(btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.callback()
        super().mousePressEvent(event)

class AdvancedSettingsPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
            }}
            QLabel {{ border: none; font-size: 13px; font-weight: bold; color: {COLORS['text_primary']}; }}
            QCheckBox, QComboBox, QLineEdit {{ border: 1px solid {COLORS['border']}; border-radius: 4px; padding: 4px; font-size: 12px; }}
        """)
        
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(15, 10, 15, 10)
        
        # Toggle Header
        self.header_btn = QPushButton("▼ Advanced Settings")
        self.header_btn.setStyleSheet("text-align: left; font-size: 14px; font-weight: bold; border: none; color: %s;" % COLORS['accent'])
        self.header_btn.setCheckable(True)
        self.header_btn.setChecked(True)
        self.header_btn.clicked.connect(self.toggle_content)
        self.main_layout.addWidget(self.header_btn)
        
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 5, 0, 5)
        
        # Compression & Bookmarks row
        row1 = QHBoxLayout()
        self.chk_compress = QCheckBox("Compress output file/files")
        self.chk_compress.setChecked(True)
        row1.addWidget(self.chk_compress)
        
        self.chk_discard_bookmarks = QCheckBox("Discard bookmarks")
        row1.addWidget(self.chk_discard_bookmarks)
        self.content_layout.addLayout(row1)
        
        # Version (Disabled due to PyMuPDF compatibility)
        # self.content_layout.addLayout(row2)
        
        # row3 = QHBoxLayout()
        # row3.addWidget(QLabel("Generated PDF documents name prefix:"))
        # self.txt_prefix = QLineEdit()
        # self.txt_prefix.setPlaceholderText("e.g. PDFTool_")
        # row3.addWidget(self.txt_prefix)
        # self.content_layout.addLayout(row3)
        
        self.main_layout.addWidget(self.content)
        
    def toggle_content(self):
        is_visible = self.header_btn.isChecked()
        self.content.setVisible(is_visible)
        self.header_btn.setText("▼ Advanced Settings" if is_visible else "▶ Advanced Settings")

    def get_settings(self):
        return {
            "compress": self.chk_compress.isChecked(),
            "discard_bookmarks": self.chk_discard_bookmarks.isChecked(),
        }

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Studio Pro (Qt Edition)")
        self.resize(1100, 800)
        self.setStyleSheet(STYLE_SHEET)
        
        self.known_passwords = {}
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        self.setup_sidebar()
        self.setup_content_area()
        
    def setup_sidebar(self):
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(240)
        
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(15, 30, 15, 30)
        layout.setSpacing(5)
        
        logo = QLabel("PDF Studio")
        logo.setStyleSheet("color: white; font-size: 24px; font-weight: bold; margin-bottom: 20px; padding-left: 10px;")
        layout.addWidget(logo)
        
        self.nav_buttons = []
        
        self.nav_buttons = [
            self.create_nav_btn("🏠 Dashboard", 0),
            self.create_nav_btn("➕ Merge PDFs", 1),
            self.create_nav_btn("✂️ Split PDF", 2),
            self.create_nav_btn("📄 Extract Pages", 3),
            self.create_nav_btn("🗜️ Compress PDF", 4),
            self.create_nav_btn("🔄 Rotate PDF", 5),
            self.create_nav_btn("🖼️ Images to PDF", 6),
            self.create_nav_btn("🗑️ Delete Pages", 7),
            self.create_nav_btn("📂 Organize PDF", 8),
            self.create_nav_btn("📝 Flatten PDF", 9),
        ]
        layout.addStretch()
        
        self.main_layout.addWidget(self.sidebar)
        
    def create_nav_btn(self, text, index):
        btn = QPushButton(text)
        btn.setObjectName("SidebarBtn")
        btn.setProperty("active", "false")
        btn.clicked.connect(lambda: self.switch_tab(index))
        self.sidebar.layout().addWidget(btn)
        self.nav_buttons.append(btn)
        return btn

    def setup_content_area(self):
        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentArea")
        
        self.init_home_tab()
        self.init_merge_tab()
        self.init_split_tab()
        self.init_extract_tab()
        self.init_compress_tab()
        self.init_rotate_tab()
        self.init_images_tab()
        self.init_delete_tab()
        self.init_organize_tab()
        self.init_flatten_tab()
        
        self.main_layout.addWidget(self.stack)
        self.switch_tab(0)

    def switch_tab(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    # --- Tab Initializers ---

    def init_home_tab(self):
        # Create a scroll area to wrap the content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(f"background-color: {COLORS['main_bg']};")
        
        container = QWidget()
        container.setStyleSheet(f"background-color: {COLORS['main_bg']};")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(40, 40, 40, 40)
        
        header = QLabel("Welcome back!")
        header.setStyleSheet(f"font-size: 32px; font-weight: bold; color: {COLORS['text_primary']};")
        layout.addWidget(header)
        
        sub = QLabel("Select a high-performance tool to manage your PDF documents.")
        sub.setStyleSheet(f"font-size: 15px; color: {COLORS['text_muted']}; margin-bottom: 30px;")
        layout.addWidget(sub)
        
        grid = QGridLayout()
        grid.setSpacing(20)
        
        tools = [
            ("➕", "Merge PDFs", "Combine multiple documents perfectly.", 1),
            ("✂️", "Split PDF", "Instantly slice a PDF into pages.", 2),
            ("📄", "Extract Pages", "Pick specific pages to save.", 3),
            ("🗜️", "Compress PDF", "Shrink the size of your documents.", 4),
            ("🔄", "Rotate PDF", "Rotate pages with ease.", 5),
            ("🖼️", "Images to PDF", "Combine photos into a professional PDF.", 6),
            ("🗑️", "Delete Pages", "Remove unwanted pages quickly.", 7),
            ("📂", "Organize PDF", "Rearrange, add, or delete pages visually.", 8),
            ("📝", "Flatten PDF", "Bake forms and notes into static content.", 9),
        ]
        
        for i, (icon, title, desc, idx) in enumerate(tools):
            grid.addWidget(Card(icon, title, desc, lambda x=idx: self.switch_tab(x)), i//2, i%2)
        
        layout.addLayout(grid)
        layout.addStretch()
        
        scroll.setWidget(container)
        self.stack.addWidget(scroll)

    def init_merge_tab(self):
        page = self.create_page_skeleton("Merge PDFs", "Combine multiple PDF documents into one.")
        layout = page.layout()
        
        toolbar = QHBoxLayout()
        btn_add = QPushButton("Add Files")
        btn_add.setObjectName("PrimaryBtn")
        btn_add.clicked.connect(self.add_merge_files)
        toolbar.addWidget(btn_add)
        
        btn_clear = QPushButton("Clear")
        btn_clear.setObjectName("SecondaryBtn")
        btn_clear.clicked.connect(self.clear_merge_list)
        toolbar.addWidget(btn_clear)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        
        self.merge_table = QTableWidget(0, 3)
        self.merge_table.setHorizontalHeaderLabels(["Filename", "Size", "Pages"])
        self.merge_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.merge_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.merge_table)
        
        # Advanced Settings
        self.merge_settings = AdvancedSettingsPanel()
        layout.addWidget(self.merge_settings)
        
        run_btn = QPushButton("Merge PDFs →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_merge)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)
        self.merge_files = []

    def init_flatten_tab(self):
        page = self.create_page_skeleton("Flatten PDF", "Bake forms, annotations, and notes into the document permanently.")
        layout = page.layout()
        
        self.flatten_input = self.create_file_selector(layout, "Select PDF:", self.browse_flatten_input)
        
        # Options
        layout.addWidget(QLabel("Quality (DPI):"))
        self.flatten_dpi = QComboBox()
        self.flatten_dpi.addItems(["100 (Low)", "200 (Medium)", "300 (High)"])
        self.flatten_dpi.setCurrentIndex(1)
        layout.addWidget(self.flatten_dpi)
        
        # Advanced Settings
        self.flatten_settings = AdvancedSettingsPanel()
        layout.addWidget(self.flatten_settings)
        
        layout.addStretch()
        
        run_btn = QPushButton("Flatten and Save →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_flatten)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)

    def init_split_tab(self):
        page = self.create_page_skeleton("Split PDF", "Divide a single PDF into one-page documents.")
        layout = page.layout()
        
        self.split_input = self.create_file_selector(layout, "Select PDF to split:", self.browse_split_input)
        
        # Advanced Settings
        self.split_settings = AdvancedSettingsPanel()
        layout.addWidget(self.split_settings)
        
        layout.addStretch()
        
        run_btn = QPushButton("Split PDF →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_split)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)

    def init_extract_tab(self):
        page = self.create_page_skeleton("Extract Pages", "Create a new PDF from selected pages.")
        layout = page.layout()
        
        self.extract_input = self.create_file_selector(layout, "Select source PDF:", self.browse_extract_input)
        
        layout.addWidget(QLabel("Pages to extract (e.g. 1, 3-5, 8-end):"))
        self.extract_pages_edit = QLineEdit()
        self.extract_pages_edit.setPlaceholderText("Enter page numbers or ranges...")
        layout.addWidget(self.extract_pages_edit)
        
        # Advanced Settings
        self.extract_settings = AdvancedSettingsPanel()
        layout.addWidget(self.extract_settings)
        
        layout.addStretch()
        
        run_btn = QPushButton("Extract Pages →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_extract)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)

    def init_compress_tab(self):
        page = self.create_page_skeleton("Compress PDF", "Optimize and shrink PDF file size.")
        layout = page.layout()
        
        self.compress_input = self.create_file_selector(layout, "Select PDF to compress:", self.browse_compress_input)
        
        layout.addWidget(QLabel("Compression Level:"))
        self.compress_level = QComboBox()
        self.compress_level.addItems(["Low", "Medium", "High"])
        self.compress_level.setCurrentText("Medium")
        layout.addWidget(self.compress_level)
        
        # Advanced Settings
        self.compress_settings = AdvancedSettingsPanel()
        layout.addWidget(self.compress_settings)
        
        layout.addStretch()
        
        run_btn = QPushButton("Compress PDF →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_compress)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)

    def init_rotate_tab(self):
        page = self.create_page_skeleton("Rotate PDF", "Select pages to rotate or rotate the entire document.")
        layout = page.layout()
        
        self.rotate_input = self.create_file_selector(layout, "Select PDF to rotate:", self.browse_rotate_input)
        
        # Grid controls
        ctrl_layout = QHBoxLayout()
        btn_sel_all = QPushButton("Select All")
        btn_sel_all.setProperty("class", "SecondaryBtn") # Using styles
        btn_sel_all.clicked.connect(self.rotate_select_all)
        ctrl_layout.addWidget(btn_sel_all)
        
        btn_desel_all = QPushButton("Deselect All")
        btn_desel_all.clicked.connect(self.rotate_deselect_all)
        ctrl_layout.addWidget(btn_desel_all)
        
        btn_rot_sel = QPushButton("Rotate Selected +90°")
        btn_rot_sel.clicked.connect(self.rotate_selected_click)
        ctrl_layout.addWidget(btn_rot_sel)
        
        ctrl_layout.addStretch()
        
        layout.addLayout(ctrl_layout)
        
        # Scroll area for thumbnails
        self.rotate_scroll = QScrollArea()
        self.rotate_scroll.setWidgetResizable(True)
        self.rotate_scroll.setStyleSheet(f"background-color: #f1f2f6; border: 1px solid {COLORS['border']}; border-radius: 10px;")
        
        self.rotate_grid_widget = QWidget()
        self.rotate_grid = QGridLayout(self.rotate_grid_widget)
        self.rotate_grid.setSpacing(15)
        self.rotate_scroll.setWidget(self.rotate_grid_widget)
        layout.addWidget(self.rotate_scroll)
        
        # Advanced Settings
        self.rotate_settings = AdvancedSettingsPanel()
        layout.addWidget(self.rotate_settings)
        
        self.rotate_thumbnails = []
        
        self.rotate_run_btn = QPushButton("Save Rotated PDF →")
        self.rotate_run_btn.setObjectName("PrimaryBtn")
        self.rotate_run_btn.setFixedHeight(50)
        self.rotate_run_btn.clicked.connect(self.run_rotate)
        layout.addWidget(self.rotate_run_btn)
        
        self.stack.addWidget(page)

    def init_images_tab(self):
        page = self.create_page_skeleton("Images to PDF", "Convert a collection of images to a PDF file.")
        layout = page.layout()
        
        toolbar = QHBoxLayout()
        btn_add = QPushButton("Add Images")
        btn_add.setObjectName("PrimaryBtn")
        btn_add.clicked.connect(self.add_images)
        toolbar.addWidget(btn_add)
        
        btn_clear = QPushButton("Clear")
        btn_clear.setObjectName("SecondaryBtn")
        btn_clear.clicked.connect(self.clear_images_list)
        toolbar.addWidget(btn_clear)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        
        self.images_table = QTableWidget(0, 2)
        self.images_table.setHorizontalHeaderLabels(["Image Path", "Size"])
        self.images_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        layout.addWidget(self.images_table)
        
        # Advanced Settings
        self.images_settings = AdvancedSettingsPanel()
        layout.addWidget(self.images_settings)
        
        run_btn = QPushButton("Generate PDF →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_images_to_pdf)
        layout.addWidget(run_btn)
        
        self.stack.addWidget(page)
        self.image_files = []

    def init_delete_tab(self):
        page = self.create_page_skeleton("Delete Pages", "Remove specific pages or ranges from a PDF.")
        layout = page.layout()
        
        self.delete_input = self.create_file_selector(layout, "Select PDF:", self.browse_delete_input)
        
        layout.addWidget(QLabel("Pages to delete (e.g. 1, 3-5, 8):"))
        self.delete_pages_edit = QLineEdit()
        self.delete_pages_edit.setPlaceholderText("Enter page numbers to remove...")
        layout.addWidget(self.delete_pages_edit)
        
        # Advanced Settings
        self.delete_settings = AdvancedSettingsPanel()
        layout.addWidget(self.delete_settings)
        
        layout.addStretch()
        
        run_btn = QPushButton("Save New PDF →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_delete)
        layout.addWidget(run_btn)
        self.stack.addWidget(page)

    def init_organize_tab(self):
        page = self.create_page_skeleton("Organize PDF", "Rearrange, add, or delete pages visually.")
        layout = page.layout()
        
        toolbar = QHBoxLayout()
        btn_add = QPushButton("+ Add PDF File")
        btn_add.setObjectName("PrimaryBtn")
        btn_add.clicked.connect(self.add_organize_files)
        toolbar.addWidget(btn_add)
        
        btn_blank = QPushButton("+ Add Blank Page")
        btn_blank.setObjectName("SecondaryBtn")
        btn_blank.clicked.connect(self.add_blank_page)
        toolbar.addWidget(btn_blank)
        
        btn_clear = QPushButton("Clear All")
        btn_clear.clicked.connect(self.clear_organize_workspace)
        toolbar.addWidget(btn_clear)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        
        # Workspace
        self.org_scroll = QScrollArea()
        self.org_scroll.setWidgetResizable(True)
        self.org_scroll.setStyleSheet(f"background-color: #f1f2f6; border: 1px solid {COLORS['border']}; border-radius: 10px;")
        
        self.org_grid_widget = DropZone(self)
        self.org_grid = self.org_grid_widget.layout
        self.org_scroll.setWidget(self.org_grid_widget)
        layout.addWidget(self.org_scroll)
        
        self.org_items = [] # List of OrganizeThumbnail widgets
        
        # Advanced Settings
        self.org_settings = AdvancedSettingsPanel()
        layout.addWidget(self.org_settings)
        
        run_btn = QPushButton("Save Organized PDF →")
        run_btn.setObjectName("PrimaryBtn")
        run_btn.setFixedHeight(50)
        run_btn.clicked.connect(self.run_organize)
        layout.addWidget(run_btn)
        self.stack.addWidget(page)

    # --- Helpers ---

    def create_page_skeleton(self, title, subtitle):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(15)
        
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(f"font-size: 28px; font-weight: bold; color: {COLORS['text_primary']};")
        layout.addWidget(lbl_title)
        
        lbl_sub = QLabel(subtitle)
        lbl_sub.setStyleSheet(f"font-size: 14px; color: {COLORS['text_muted']}; margin-bottom: 20px;")
        layout.addWidget(lbl_sub)
        return page

    def create_file_selector(self, parent_layout, label_text, browse_callback):
        parent_layout.addWidget(QLabel(label_text))
        h_layout = QHBoxLayout()
        edit = QLineEdit()
        edit.setReadOnly(True)
        h_layout.addWidget(edit)
        btn = QPushButton("Browse")
        btn.setObjectName("SecondaryBtn")
        btn.clicked.connect(browse_callback)
        h_layout.addWidget(btn)
        parent_layout.addLayout(h_layout)
        return edit

    def get_password(self, filepath):
        if filepath in self.known_passwords:
            return self.known_passwords[filepath]
            
        doc = fitz.open(filepath)
        if doc.is_encrypted:
            # Try empty password first
            if doc.authenticate(""):
                doc.close()
                return ""
                
            pwd, ok = QInputDialog.getText(self, "Password Required", 
                                           f"Enter password for {os.path.basename(filepath)}:", 
                                           QLineEdit.Password)
            if ok:
                if doc.authenticate(pwd):
                    self.known_passwords[filepath] = pwd
                    doc.close()
                    return pwd
                else:
                    QMessageBox.warning(self, "Error", "Incorrect password.")
            doc.close()
            return None
        doc.close()
        return ""

    # --- Button Logic ---

    def add_merge_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select PDFs", "", "PDF Files (*.pdf)")
        for f in files:
            info = self.get_file_info(f)
            row = self.merge_table.rowCount()
            self.merge_table.insertRow(row)
            self.merge_table.setItem(row, 0, QTableWidgetItem(os.path.basename(f)))
            self.merge_table.setItem(row, 1, QTableWidgetItem(info['size']))
            self.merge_table.setItem(row, 2, QTableWidgetItem(str(info['pages'])))
            self.merge_files.append(f)

    def clear_merge_list(self):
        self.merge_table.setRowCount(0)
        self.merge_files = []

    def get_file_info(self, path):
        info = {'size': '0 KB', 'pages': 0}
        try:
            size_bytes = os.path.getsize(path)
            info['size'] = f"{size_bytes/1024:.1f} KB" if size_bytes < 1024*1024 else f"{size_bytes/(1024*1024):.1f} MB"
            doc = fitz.open(path)
            info['pages'] = len(doc)
            doc.close()
        except: pass
        return info

    def render_page_to_pixmap(self, doc, page_index, scale=0.2):
        page = doc[page_index]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale))
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888)
        return QPixmap.fromImage(img)

    def browse_delete_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if f: self.delete_input.setText(f)

    def run_delete(self):
        f = self.delete_input.text()
        if not f: return
        pwd = self.get_password(f)
        if pwd is None: return
        
        pages_str = self.delete_pages_edit.text()
        if not pages_str: return
        
        try:
            # Parse page indices (1-indexed for user, 0-indexed for fitz)
            to_delete = []
            for part in pages_str.split(','):
                part = part.strip()
                if '-' in part:
                    start, end = part.split('-')
                    to_delete.extend(range(int(start)-1, int(end)))
                else:
                    to_delete.append(int(part)-1)
            
            # Remove duplicates and sort descending to prevent index issues
            to_delete = sorted(list(set(to_delete)), reverse=True)
            
            dest, _ = QFileDialog.getSaveFileName(self, "Save New PDF", "", "PDF Files (*.pdf)")
            if dest:
                s = self.delete_settings.get_settings()
                delete_pages(f, dest, to_delete, pwd, 
                            compress=s['compress'], discard_bookmarks=s['discard_bookmarks'], version=s['version'])
                QMessageBox.information(self, "Success", "Pages deleted successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to delete pages: {str(e)}")

    def add_organize_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select PDFs", "", "PDF Files (*.pdf)")
        if not files: return
        
        for f in files:
            pwd = self.get_password(f)
            if pwd is None: continue
            
            try:
                doc = fitz.open(f)
                if doc.is_encrypted: doc.authenticate(pwd)
                
                total = len(doc)
                pages_str, ok = QInputDialog.getText(
                    self, "Select Pages", 
                    f"Loading: {os.path.basename(f)}\nTotal pages: {total}\nEnter pages (e.g. 1, 3-5) or leave empty for all:",
                    QLineEdit.Normal, ""
                )
                
                if not ok: 
                    doc.close()
                    continue
                
                selected_indices = []
                if not pages_str.strip():
                    selected_indices = list(range(total))
                else:
                    for part in pages_str.split(','):
                        part = part.strip()
                        if '-' in part:
                            start, end = part.split('-')
                            selected_indices.extend(range(int(start)-1, int(end)))
                        else:
                            selected_indices.append(int(part)-1)
                
                for i in selected_indices:
                    if 0 <= i < total:
                        pixmap = self.render_page_to_pixmap(doc, i)
                        thumb = OrganizeThumbnail(f, i, pixmap, self.delete_organize_item)
                        self.org_items.append(thumb)
                doc.close()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to load {f}: {str(e)}")
        self.update_organize_grid()

    def add_blank_page(self):
        # Determine reference size from existing items if possible
        width, height = 100, 140
        if self.org_items:
            # Find first non-blank item for reference
            for item in self.org_items:
                if item.source_path:
                    width = item.pixmap.width()
                    height = item.pixmap.height()
                    break
        
        # Create a white pixmap for blank page
        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.white)
        thumb = OrganizeThumbnail(None, 0, pixmap, self.delete_organize_item)
        self.org_items.append(thumb)
        self.update_organize_grid()

    def delete_organize_item(self, item):
        if item in self.org_items:
            self.org_items.remove(item)
            item.setParent(None)
            self.update_organize_grid()

    def clear_organize_workspace(self):
        for item in self.org_items:
            item.setParent(None)
        self.org_items = []
        self.update_organize_grid()

    def update_organize_grid(self):
        # Safely remove all items from grid
        while self.org_grid.count():
            item = self.org_grid.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
            
        # Add back in current order
        for i, thumb in enumerate(self.org_items):
            self.org_grid.addWidget(thumb, i // 4, i % 4)

    def run_organize(self):
        if not self.org_items: return
        
        dest, _ = QFileDialog.getSaveFileName(self, "Save Organized PDF", "", "PDF Files (*.pdf)")
        if not dest: return

        instructions = [(item.source_path, item.page_index) for item in self.org_items]
        passwords = self.known_passwords # Use known passwords
        
        try:
            s = self.org_settings.get_settings()
            organize_pdf(instructions, dest, passwords, 
                        compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
            QMessageBox.information(self, "Success", "PDF organized successfully.")
            self.clear_organize_workspace()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to organize PDF: {str(e)}")

    def run_merge(self):
        if len(self.merge_files) < 2:
            QMessageBox.warning(self, "Warning", "Select at least 2 files.")
            return
            
        passwords = {}
        for f in self.merge_files:
            p = self.get_password(f)
            if p is None: return # User cancelled
            passwords[f] = p

        dest, _ = QFileDialog.getSaveFileName(self, "Save Merged PDF", "", "PDF Files (*.pdf)")
        if dest:
            try:
                s = self.merge_settings.get_settings()
                merge_pdfs(self.merge_files, dest, passwords, 
                          compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "PDFs merged successfully.")
                self.clear_merge_list()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def browse_flatten_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF to Flatten", "", "PDF Files (*.pdf)")
        if f: self.flatten_input.setText(f)

    def run_flatten(self):
        f = self.flatten_input.text()
        if not f: return
        
        pwd = self.get_password(f)
        if pwd is None: return
        
        dpi_str = self.flatten_dpi.currentText()
        dpi = int(dpi_str.split()[0])
        
        dest, _ = QFileDialog.getSaveFileName(self, "Save Flattened PDF", "", "PDF Files (*.pdf)")
        if dest:
            try:
                s = self.flatten_settings.get_settings()
                flatten_pdf(f, dest, pwd, dpi, 
                           compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "PDF flattened successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def browse_split_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if f: self.split_input.setText(f)

    def run_split(self):
        f = self.split_input.text()
        if not f: return
        
        pwd = self.get_password(f)
        if pwd is None: return
        
        dest = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if dest:
            try:
                s = self.split_settings.get_settings()
                # Apply settings to output files
                split_pdf(f, dest, pwd, 
                          compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", f"PDF split into individual pages in: {dest}")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def browse_extract_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if f: self.extract_input.setText(f)

    def run_extract(self):
        f = self.extract_input.text()
        if not f: return
        
        pwd = self.get_password(f)
        if pwd is None: return
        
        pages_str = self.extract_pages_edit.text()
        if not pages_str: return
        
        try:
            # Parse pages
            selected = []
            for part in pages_str.split(','):
                part = part.strip()
                if '-' in part:
                    start, end = part.split('-')
                    # Handle 'end' keyword for the end of the document
                    if end.lower() == 'end':
                        doc = fitz.open(f)
                        total_pages = len(doc)
                        doc.close()
                        selected.extend(range(int(start)-1, total_pages))
                    else:
                        selected.extend(range(int(start)-1, int(end)))
                else:
                    selected.append(int(part)-1)
            
            dest, _ = QFileDialog.getSaveFileName(self, "Save Extracted PDF", "", "PDF Files (*.pdf)")
            if dest:
                s = self.extract_settings.get_settings()
                extract_pages(f, selected, dest, pwd, 
                             compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "Pages extracted successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def browse_compress_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if f: self.compress_input.setText(f)

    def run_compress(self):
        f = self.compress_input.text()
        if not f: return
        pwd = self.get_password(f)
        if pwd is None: return
        
        dest, _ = QFileDialog.getSaveFileName(self, "Save Compressed PDF", "", "PDF Files (*.pdf)")
        if dest:
            try:
                level = self.compress_level.currentText()
                s = self.compress_settings.get_settings()
                compress_pdf(f, dest, pwd, level, 
                            discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "PDF compressed.")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def browse_rotate_input(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if f: 
            self.rotate_input.setText(f)
            self.load_rotate_thumbnails(f)

    def load_rotate_thumbnails(self, path):
        # Clear existing
        for t in self.rotate_thumbnails:
            t.setParent(None)
        self.rotate_thumbnails = []
        
        pwd = self.get_password(path)
        if pwd is None: return
        
        try:
            doc = fitz.open(path)
            if doc.is_encrypted:
                doc.authenticate(pwd)
            
            for i in range(len(doc)):
                pixmap = self.render_page_to_pixmap(doc, i)
                
                thumb = PageThumbnail(i, pixmap)
                self.rotate_grid.addWidget(thumb, i // 4, i % 4)
                self.rotate_thumbnails.append(thumb)
            
            doc.close()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load thumbnails: {str(e)}")

    def rotate_select_all(self):
        for t in self.rotate_thumbnails:
            t.checkbox.setChecked(True)

    def rotate_deselect_all(self):
        for t in self.rotate_thumbnails:
            t.checkbox.setChecked(False)

    def rotate_selected_click(self):
        for t in self.rotate_thumbnails:
            if t.checkbox.isChecked():
                t.rotate(90)

    def run_rotate(self):
        f = self.rotate_input.text()
        if not f: return
        pwd = self.get_password(f)
        if pwd is None: return
        
        # Gather rotation data
        rotation_data = {}
        has_changes = False
        for t in self.rotate_thumbnails:
            if t.current_rotation != 0:
                rotation_data[t.page_index] = t.current_rotation
                has_changes = True
        
        if not has_changes:
            QMessageBox.information(self, "Info", "No rotations performed.")
            return

        dest, _ = QFileDialog.getSaveFileName(self, "Save Rotated PDF", "", "PDF Files (*.pdf)")
        if dest:
            try:
                s = self.rotate_settings.get_settings()
                rotate_pdf(f, dest, rotation_data, pwd,
                           compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "PDF rotated successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def add_images(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select Images", "", "Image Files (*.jpg *.png *.jpeg)")
        for f in files:
            row = self.images_table.rowCount()
            self.images_table.insertRow(row)
            self.images_table.setItem(row, 0, QTableWidgetItem(f))
            size_kb = os.path.getsize(f)/1024
            self.images_table.setItem(row, 1, QTableWidgetItem(f"{size_kb:.1f} KB"))
            self.image_files.append(f)

    def clear_images_list(self):
        self.images_table.setRowCount(0)
        self.image_files = []

    def run_images_to_pdf(self):
        if not self.image_files: return
        dest, _ = QFileDialog.getSaveFileName(self, "Save Image PDF", "", "PDF Files (*.pdf)")
        if dest:
            try:
                s = self.images_settings.get_settings()
                images_to_pdf(self.image_files, dest, 
                             compress=s['compress'], discard_bookmarks=s['discard_bookmarks'])
                QMessageBox.information(self, "Success", "PDF created from images.")
                self.clear_images_list()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Set a safe default font size to prevent "Point size <= 0 (-1)" warnings on some systems
    default_font = app.font()
    if default_font.pointSize() <= 0:
        default_font.setPointSize(10)
    app.setFont(default_font)
    
    window = MainWindow()
    window.show()
    
    exit_code = app.exec()
    del window # Clean up window before app destruction to avoid font warnings
    sys.exit(exit_code)
