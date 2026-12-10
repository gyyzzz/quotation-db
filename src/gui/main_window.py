"""
PyQt6 主窗口
"""
import sys
import sqlite3
from html import escape
from datetime import datetime
from typing import List, Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QTextEdit, QFileDialog, QMessageBox,
    QHeaderView, QSplitter, QStatusBar, QDialog, QFormLayout,
    QDateEdit, QDoubleSpinBox, QFrame, QCheckBox
)
from PyQt6.QtCore import Qt, QDate, QSize, QSignalBlocker, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QFontDatabase

from src.gui.styles import MAIN_STYLE, TABLE_COLUMN_WIDTHS, COLORS
from src.gui.icons import ComboBox, icon
from src.database.models import Quotation, ImportResult
from src.database.db_manager import db
from src.services.quotation_service import quotation_service
from src.services.excel_service import excel_service
from src.services.merge_service import merge_service
from src.utils.config import APP_NAME, CURRENCY_OPTIONS, SOURCE_TYPE_OPTIONS


def action_button(text, icon_name, style="", tooltip=""):
    button = QPushButton(text)
    button.setIcon(icon(icon_name, "#ffffff" if style == "primaryBtn" else COLORS['gray']))
    button.setIconSize(QSize(17, 17))
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setMinimumHeight(36)
    if style:
        button.setObjectName(style)
    if tooltip:
        button.setToolTip(tooltip)
    button.setAccessibleName(tooltip or text)
    if not text:
        button.setFixedSize(36, 36)
        button.setStyleSheet("padding: 8px;")
    return button


class QueryPanel(QWidget):
    """查询面板"""

    search_triggered = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setObjectName("queryPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignmentFlag.AlignBottom)

        # 件号输入
        self.part_number_input = QLineEdit()
        self.part_number_input.setPlaceholderText("件号")
        self.part_number_input.setMinimumWidth(140)
        self.part_number_input.returnPressed.connect(self._on_search)

        # 品名输入
        self.part_name_input = QLineEdit()
        self.part_name_input.setPlaceholderText("中文 / 外文品名")
        self.part_name_input.setMinimumWidth(140)
        self.part_name_input.returnPressed.connect(self._on_search)

        for label, control, stretch in [
            ("件号", self.part_number_input, 3),
            ("品名", self.part_name_input, 3),
        ]:
            field_layout = QVBoxLayout()
            field_layout.setSpacing(7)
            field_label = QLabel(label)
            field_label.setObjectName("fieldLabel")
            field_layout.addWidget(field_label)
            field_layout.addWidget(control)
            layout.addLayout(field_layout, stretch)

        # 查询按钮
        self.search_btn = action_button("查询", "search", "primaryBtn")
        self.search_btn.setMinimumWidth(100)
        self.search_btn.clicked.connect(self._on_search)
        layout.addWidget(self.search_btn, 0, Qt.AlignmentFlag.AlignBottom)

        # 清空按钮
        self.clear_btn = action_button("", "rotate-ccw", tooltip="清空查询条件")
        self.clear_btn.clicked.connect(self._on_clear)
        layout.addWidget(self.clear_btn, 0, Qt.AlignmentFlag.AlignBottom)


    def _on_search(self):
        part_number = self.part_number_input.text().strip()
        part_name = self.part_name_input.text().strip()
        self.search_triggered.emit(part_number, part_name)

    def _on_clear(self):
        self.part_number_input.clear()
        self.part_name_input.clear()
        self._on_search()


class ResultTable(QTableWidget):
    """结果表格"""

    item_selected = pyqtSignal(object)  # Quotation对象
    item_double_clicked = pyqtSignal(object)

    HEADERS = ['件号', '品名中文', '品名外文', '客户名称', '供应商名称',
               '供应商报价', '供应商报价币种', '我的报价', '我的报价币种',
               '原厂副厂', '报价日期', '来源订单']

    def __init__(self):
        super().__init__()
        self._quotations = []
        self._init_ui()

    def _init_ui(self):
        self.setColumnCount(len(self.HEADERS))
        self.setHorizontalHeaderLabels(self.HEADERS)

        # 设置表头
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)

        # 设置列宽
        for col, header_name in enumerate(self.HEADERS):
            width = TABLE_COLUMN_WIDTHS.get(header_name, 100)
            self.setColumnWidth(col, width)

        # 选择行为
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(42)
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setFixedHeight(40)
        self.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)

        self.empty_state = QWidget(self.viewport())
        self.empty_state.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        empty_layout = QVBoxLayout(self.empty_state)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(12)
        empty_icon = QLabel()
        empty_icon.setPixmap(icon("file-spreadsheet", "#a6b5ae").pixmap(36, 36))
        empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_title = QLabel("暂无报价记录")
        empty_title.setObjectName("mutedLabel")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(empty_icon)
        empty_layout.addWidget(empty_title)

        # 连接信号
        self.itemSelectionChanged.connect(self._on_selection_changed)
        self.cellDoubleClicked.connect(self._on_double_click)

    def set_data(self, quotations: List[Quotation]):
        """设置表格数据"""
        self.blockSignals(True)
        try:
            self.clearSelection()
            self.setCurrentCell(-1, -1)
            self.clearContents()
            self._quotations = quotations
            self.setRowCount(len(quotations))
            for row, q in enumerate(quotations):
                self._set_row_data(row, q)
        finally:
            self.blockSignals(False)
        self.item_selected.emit(None)
        self.empty_state.setVisible(not quotations)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "empty_state"):
            self.empty_state.setGeometry(self.viewport().rect())

    def _set_row_data(self, row: int, q: Quotation):
        """设置行数据"""
        items = [
            q.part_number,
            q.part_name_cn,
            q.part_name_en,
            q.customer_name,
            q.supplier_name,
            f"{q.supplier_price:.2f}" if q.supplier_price is not None else "",
            q.supplier_currency,
            f"{q.my_price:.2f}" if q.my_price is not None else "",
            q.my_currency,
            q.source_type,
            q.quote_date.strftime("%Y-%m-%d") if q.quote_date else "",
            q.source_file,
        ]

        for col, value in enumerate(items):
            item = QTableWidgetItem(str(value))
            item.setData(Qt.ItemDataRole.UserRole, q.id)  # 存储ID
            item.setToolTip(str(value))
            if col in (5, 7):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            elif col in (6, 8, 9, 10):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if col == 0:
                font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
                font.setWeight(QFont.Weight.Medium)
                item.setFont(font)
                item.setForeground(QColor(COLORS['primary']))
            elif col == 5:
                font = QFont()
                font.setWeight(QFont.Weight.DemiBold)
                item.setFont(font)
            elif col in (6, 8):
                item.setForeground(QColor(COLORS['info'] if value == "USD" else COLORS['primary']))
            self.setItem(row, col, item)

    def _on_selection_changed(self):
        self.item_selected.emit(self.get_selected_quotation())

    def _on_double_click(self, row: int, col: int):
        if 0 <= row < len(self._quotations):
            self.item_double_clicked.emit(self._quotations[row])

    def get_selected_quotation(self) -> Optional[Quotation]:
        """仅选中一条时返回记录，避免多选时编辑错误对象。"""
        quotations = self.get_selected_quotations()
        return quotations[0] if len(quotations) == 1 else None

    def get_selected_quotations(self) -> List[Quotation]:
        """按表格行顺序返回选中记录，每行只返回一次。"""
        rows = sorted(index.row() for index in self.selectionModel().selectedRows())
        return [self._quotations[row] for row in rows if 0 <= row < len(self._quotations)]

    def get_all_quotations(self) -> List[Quotation]:
        """获取所有报价记录"""
        return self._quotations


class HistoryPanel(QTextEdit):
    """历史记录面板"""

    def __init__(self):
        super().__init__()
        self.setObjectName("historyPanel")
        self.setReadOnly(True)
        self.setMinimumHeight(72)
        self.setMaximumHeight(180)
        self.setPlaceholderText("未选择报价记录")

    def show_history(self, quotations: List[Quotation]):
        """显示历史记录"""
        if not quotations:
            self.setPlainText("无历史记录")
            return

        lines = []
        for q in quotations:
            date_str = q.quote_date.strftime("%Y-%m-%d") if q.quote_date else "日期未知"
            price_str = f"供应商报价: {q.supplier_price:.2f} {escape(q.supplier_currency)}"
            my_price_str = (f"我的报价: {q.my_price:.2f} {escape(q.my_currency)}"
                            if q.my_price is not None else "我的报价: 未填写")
            line = (
                '<p style="margin: 8px 0;">'
                f'<span style="color: #77808c;">{date_str}</span>&nbsp;&nbsp;&nbsp;'
                f'{escape(q.supplier_name)}&nbsp;&nbsp;&nbsp;'
                f'<span style="color: #18785d; font-weight: 600;">{price_str}</span>'
                f'&nbsp;&nbsp;&nbsp;{my_price_str}&nbsp;&nbsp;&nbsp;'
                f'<span style="color: #77808c;">{escape(q.source_type)}</span></p>'
            )
            lines.append(line)

        self.setHtml("".join(lines))


class ImportDialog(QDialog):
    """导入对话框"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("导入报价单")
        self.setMinimumWidth(640)
        self.setStyleSheet(MAIN_STYLE)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)
        title = QLabel("导入报价单")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        # 文件选择
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("选择Excel文件:"))
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        file_layout.addWidget(self.file_path_edit)
        self.browse_btn = action_button("选择文件", "file-spreadsheet")
        self.browse_btn.clicked.connect(self._on_browse)
        file_layout.addWidget(self.browse_btn)
        layout.addLayout(file_layout)

        # 结果预览
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(200)
        layout.addWidget(QLabel("导入预览:"))
        layout.addWidget(self.preview_text)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.import_btn = action_button("导入", "upload", "primaryBtn")
        self.import_btn.clicked.connect(self._on_import)
        btn_layout.addWidget(self.import_btn)
        self.cancel_btn = action_button("取消", "rotate-ccw", "ghostBtn")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self._file_paths = []

    def _on_browse(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择Excel文件", "", "Excel文件 (*.xlsx *.xls);;所有文件 (*)"
        )
        if files:
            self._file_paths = files
            self.file_path_edit.setText(f"已选择 {len(files)} 个文件")
            self._preview_files()

    def _preview_files(self):
        if not self._file_paths:
            return

        preview_text = []

        previews = merge_service.preview_multiple_files(self._file_paths)
        for file_path, result in zip(self._file_paths, previews):
            file_name = file_path.split("/")[-1]
            preview_text.append(f"文件: {file_name}")
            preview_text.append(f"  总行数: {result['total_rows']}")
            preview_text.append(f"  新记录: {result['stats']['new']}")
            preview_text.append(f"  价格相同: {result['stats']['same_price']}")
            preview_text.append(f"  价格变化: {result['stats']['price_changed']}")
            if result['errors']:
                preview_text.append(f"  错误: {len(result['errors'])}")
            preview_text.append("")

        self.preview_text.setPlainText("\n".join(preview_text))

    def _on_import(self):
        if not self._file_paths:
            QMessageBox.warning(self, "警告", "请先选择Excel文件")
            return

        # 执行导入
        if len(self._file_paths) == 1:
            result = merge_service.import_from_excel(self._file_paths[0])
        else:
            result_dict = merge_service.import_multiple_files(self._file_paths)
            result = ImportResult(
                total_rows=result_dict['summary']['total_rows'],
                inserted=result_dict['summary']['total_inserted'],
                skipped_same_price=result_dict['summary']['total_skipped'],
                updated=result_dict['summary']['total_updated'],
                errors=[f"{entry['file']}: {error}"
                        for entry in result_dict['results']
                        for error in entry['result'].errors]
            )

        # 显示结果
        msg = f"""导入完成！

总行数: {result.total_rows}
新增记录: {result.inserted}
跳过(价格相同): {result.skipped_same_price}
更新历史: {result.updated}
"""
        if result.errors:
            msg += f"\n错误数: {len(result.errors)}"
            msg += "\n" + "\n".join(result.errors[:10])

        QMessageBox.information(self, "导入结果", msg)
        self.accept()

class AddEditDialog(QDialog):
    """添加/编辑对话框"""

    def __init__(self, quotation: Quotation = None, parent=None):
        super().__init__(parent)
        self.quotation = quotation
        self.setWindowTitle("编辑报价记录" if quotation else "添加报价记录")
        self.setMinimumWidth(520)
        self.setStyleSheet(MAIN_STYLE)
        self._init_ui()

        if quotation:
            self._load_data(quotation)

    def _init_ui(self):
        layout = QFormLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setHorizontalSpacing(20)
        layout.setVerticalSpacing(12)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        # 件号
        self.part_number_edit = QLineEdit()
        layout.addRow("件号*:", self.part_number_edit)

        # 品名中文
        self.part_name_cn_edit = QLineEdit()
        layout.addRow("品名中文:", self.part_name_cn_edit)

        # 品名外文
        self.part_name_en_edit = QLineEdit()
        layout.addRow("品名外文:", self.part_name_en_edit)

        # 客户名称
        self.customer_edit = QLineEdit()
        layout.addRow("客户名称:", self.customer_edit)

        # 供应商名称
        self.supplier_edit = QLineEdit()
        layout.addRow("供应商名称*:", self.supplier_edit)

        # 供应商报价
        self.supplier_price_spin = QDoubleSpinBox()
        self.supplier_price_spin.setRange(0, 999999999)
        self.supplier_price_spin.setDecimals(2)
        layout.addRow("供应商报价*:", self.supplier_price_spin)
        self.supplier_currency_combo = ComboBox()
        self.supplier_currency_combo.addItems(CURRENCY_OPTIONS)
        layout.addRow("供应商报价币种:", self.supplier_currency_combo)

        # 我的报价
        self.my_price_spin = QDoubleSpinBox()
        self.my_price_spin.setRange(-0.01, 999999999)
        self.my_price_spin.setDecimals(2)
        self.my_price_spin.setSpecialValueText("未填写")
        self.my_price_spin.setValue(self.my_price_spin.minimum())
        layout.addRow("我的报价:", self.my_price_spin)

        self.my_currency_combo = ComboBox()
        self.my_currency_combo.addItems(CURRENCY_OPTIONS)
        layout.addRow("我的报价币种:", self.my_currency_combo)

        # 原厂副厂
        self.source_type_combo = ComboBox()
        self.source_type_combo.addItem("")  # 空选项
        self.source_type_combo.addItems(SOURCE_TYPE_OPTIONS)
        layout.addRow("原厂副厂:", self.source_type_combo)

        # 报价日期
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setSpecialValueText("未填写")
        self.date_edit.setDate(QDate.currentDate())
        layout.addRow("报价日期:", self.date_edit)

        # 来源订单
        self.source_file_edit = QLineEdit()
        layout.addRow("来源订单:", self.source_file_edit)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.save_btn = action_button("保存", "pencil", "primaryBtn")
        self.save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(self.save_btn)
        self.cancel_btn = action_button("取消", "rotate-ccw", "ghostBtn")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)
        layout.addRow(btn_layout)

    def _load_data(self, q: Quotation):
        self.part_number_edit.setText(q.part_number)
        self.part_name_cn_edit.setText(q.part_name_cn)
        self.part_name_en_edit.setText(q.part_name_en)
        self.customer_edit.setText(q.customer_name)
        self.supplier_edit.setText(q.supplier_name)
        self.supplier_price_spin.setValue(q.supplier_price)
        self.my_price_spin.setValue(q.my_price if q.my_price is not None
                                    else self.my_price_spin.minimum())

        for control, currency in ((self.supplier_currency_combo, q.supplier_currency),
                                  (self.my_currency_combo, q.my_currency)):
            if control.findText(currency) < 0:
                control.addItem(currency)
            control.setCurrentText(currency)

        if q.source_type in SOURCE_TYPE_OPTIONS:
            self.source_type_combo.setCurrentText(q.source_type)

        if q.quote_date:
            self.date_edit.setDate(QDate(q.quote_date.year, q.quote_date.month, q.quote_date.day))
        else:
            self.date_edit.setDate(self.date_edit.minimumDate())

        self.source_file_edit.setText(q.source_file)

    def _on_save(self):
        # 验证必填字段
        if not self.part_number_edit.text().strip():
            QMessageBox.warning(self, "警告", "件号为必填字段")
            return
        if not self.supplier_edit.text().strip():
            QMessageBox.warning(self, "警告", "供应商名称为必填字段")
            return
        if self.supplier_price_spin.value() == 0:
            QMessageBox.warning(self, "警告", "供应商报价不能为0")
            return

        self.accept()

    def get_quotation(self) -> Quotation:
        qdate = self.date_edit.date()
        quote_date = (datetime(qdate.year(), qdate.month(), qdate.day())
                      if qdate != self.date_edit.minimumDate() else None)

        return Quotation(
            id=self.quotation.id if self.quotation else None,
            part_number=self.part_number_edit.text().strip(),
            part_name_cn=self.part_name_cn_edit.text().strip(),
            part_name_en=self.part_name_en_edit.text().strip(),
            customer_name=self.customer_edit.text().strip(),
            supplier_name=self.supplier_edit.text().strip(),
            supplier_price=self.supplier_price_spin.value(),
            my_price=self.my_price_spin.value() if self.my_price_spin.value() >= 0 else None,
            supplier_currency=self.supplier_currency_combo.currentText(),
            my_currency=self.my_currency_combo.currentText(),
            source_type=self.source_type_combo.currentText(),
            quote_date=quote_date,
            source_file=self.source_file_edit.text().strip(),
        )


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1000, 680)
        self.resize(1440, 900)
        self._init_ui()
        self._load_initial_data()

    def _init_ui(self):
        # 应用样式
        self.setStyleSheet(MAIN_STYLE)

        # 中央部件
        central_widget = QWidget()
        central_widget.setObjectName("workspace")
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(28, 24, 28, 20)
        main_layout.setSpacing(18)

        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)
        brand = QLabel()
        brand.setPixmap(icon("database", COLORS['primary']).pixmap(30, 30))
        brand.setFixedSize(42, 48)
        header_layout.addWidget(brand)
        heading = QVBoxLayout()
        heading.setSpacing(4)
        title = QLabel("客户报价数据库")
        title.setObjectName("pageTitle")
        heading.addWidget(title)
        subtitle = QLabel("QUOTATION WORKSPACE")
        subtitle.setObjectName("subtitle")
        heading.addWidget(subtitle)
        header_layout.addLayout(heading)
        header_layout.addStretch()
        self.template_btn = action_button("", "file-spreadsheet", "ghostBtn", "下载导入模板")
        self.template_btn.clicked.connect(self._on_download_template)
        header_layout.addWidget(self.template_btn)
        self.import_btn = action_button("导入报价单", "upload")
        self.import_btn.clicked.connect(self._on_import)
        header_layout.addWidget(self.import_btn)
        self.add_btn = action_button("新增报价", "plus", "primaryBtn")
        self.add_btn.clicked.connect(self._on_add)
        header_layout.addWidget(self.add_btn)
        main_layout.addLayout(header_layout)

        summary_layout = QHBoxLayout()
        self.summary_label = QLabel()
        self.summary_label.setObjectName("mutedLabel")
        summary_layout.addWidget(self.summary_label)
        summary_layout.addStretch()
        local_badge = QLabel("本地数据库")
        local_badge.setObjectName("localBadge")
        summary_layout.addWidget(local_badge)
        main_layout.addLayout(summary_layout)

        main_layout.addWidget(self._create_quotation_workspace(), 1)

        self.export_btn = action_button("导出全部", "download", tooltip="导出当前查询的全部结果")
        self.export_btn.clicked.connect(self._on_export)
        self.export_selected_btn = action_button("导出选中", "download", tooltip="仅导出选中的报价记录")
        self.export_selected_btn.clicked.connect(lambda: self._on_export(selected_only=True))
        self.edit_btn = action_button("", "pencil", tooltip="编辑选中报价")
        self.edit_btn.clicked.connect(self._on_edit)
        self.delete_btn = action_button("", "trash-2", "dangerBtn", "删除选中报价")
        self.delete_btn.clicked.connect(self._on_delete)
        self.selection_label = QLabel("未选择记录")
        self.selection_label.setObjectName("selectionLabel")
        self.selection_label.setFixedWidth(130)
        self.selection_label.setTextFormat(Qt.TextFormat.PlainText)
        for widget in (self.selection_label, self.edit_btn, self.delete_btn,
                       self.export_selected_btn, self.export_btn):
            self.actions_layout.addWidget(widget)
        self._update_selection_actions()

        # 状态栏
        self.status_bar = QStatusBar()
        self.status_bar.setSizeGripEnabled(False)
        self.status_bar.setContentsMargins(16, 3, 16, 3)
        self.setStatusBar(self.status_bar)
        self._update_status()

    def _create_quotation_workspace(self) -> QWidget:
        """查询、结果与历史共用一个工作区。"""
        workspace = QWidget()
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 查询面板
        self.query_panel = QueryPanel()
        self.query_panel.search_triggered.connect(self._on_search)
        layout.addWidget(self.query_panel)

        results_toolbar = QWidget()
        results_toolbar.setObjectName("resultsToolbar")
        results_toolbar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        results_layout = QHBoxLayout(results_toolbar)
        results_layout.setContentsMargins(20, 14, 20, 14)
        results_layout.setSpacing(10)
        results_title = QLabel("报价记录")
        results_title.setObjectName("sectionTitle")
        results_layout.addWidget(results_title)
        self.result_count = QLabel("0 条")
        self.result_count.setObjectName("countBadge")
        results_layout.addWidget(self.result_count)
        self.select_all = QCheckBox("全选")
        self.select_all.setTristate(True)
        self.select_all.setToolTip("全选或取消选择当前查询结果")
        self.select_all.clicked.connect(self._select_all_rows)
        results_layout.addWidget(self.select_all)
        results_layout.addStretch()
        self.actions_layout = results_layout
        layout.addWidget(results_toolbar)

        # 分割器（结果表格 + 历史记录）
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(1)

        # 结果表格
        self.result_table = ResultTable()
        self.result_table.item_selected.connect(self._on_item_selected)
        self.result_table.item_double_clicked.connect(self._on_edit)
        splitter.addWidget(self.result_table)

        # 历史记录面板
        history_group = QWidget()
        history_group.setObjectName("historySection")
        history_group.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        history_layout = QVBoxLayout(history_group)
        history_layout.setContentsMargins(20, 14, 20, 12)
        history_layout.setSpacing(10)
        history_heading = QHBoxLayout()
        history_title = QLabel("历史报价")
        history_title.setObjectName("sectionTitle")
        history_heading.addWidget(history_title)
        self.history_context = QLabel()
        self.history_context.setObjectName("mutedLabel")
        self.history_context.setTextFormat(Qt.TextFormat.PlainText)
        self.history_context.setMinimumWidth(0)
        history_heading.addWidget(self.history_context)
        history_heading.setStretch(1, 1)
        history_layout.addLayout(history_heading)
        self.history_panel = HistoryPanel()
        history_layout.addWidget(self.history_panel)
        splitter.addWidget(history_group)

        # 设置分割比例
        history_group.setMinimumHeight(108)
        history_group.setMaximumHeight(180)
        splitter.setSizes([600, 120])
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)

        layout.addWidget(splitter)

        return workspace

    def _load_initial_data(self):
        """加载初始数据"""
        self.query_panel._on_search()
        self._update_status()

    def _on_search(self, part_number: str, part_name: str):
        """搜索"""
        quotations = quotation_service.search(part_number, part_name)
        self.result_table.set_data(quotations)
        self.result_count.setText(f"{len(quotations):,} 条")
        self._update_status()

        if quotations:
            self.status_bar.showMessage(f"找到 {len(quotations)} 条记录")
        else:
            self.status_bar.showMessage("未找到匹配记录")

    def _on_item_selected(self, quotation: Quotation):
        """选中项变化"""
        self._update_select_all()
        if quotation is None:
            self.history_panel.clear()
            self.history_context.clear()
            if hasattr(self, "edit_btn"):
                self._update_selection_actions()
            return
        history = db.get_history(quotation.part_number, quotation.supplier_name)
        self.history_panel.show_history(history)
        context = f"{quotation.part_number}  /  {quotation.supplier_name}"
        self.history_context.setToolTip(context)
        self.history_context.setText(self.history_context.fontMetrics().elidedText(
            context, Qt.TextElideMode.ElideRight, 650
        ))
        self._update_selection_actions()

    def _update_selection_actions(self):
        quotations = self.result_table.get_selected_quotations()
        count = len(quotations)
        self.edit_btn.setEnabled(count == 1)
        self.delete_btn.setEnabled(count > 0)
        self.export_selected_btn.setEnabled(count > 0)
        self.delete_btn.setToolTip(f"删除选中的 {count} 条报价" if count else "删除选中报价")
        text = f"已选择 {count:,} 条" if count else "未选择记录"
        self.selection_label.setToolTip(text)
        metrics = self.selection_label.fontMetrics()
        self.selection_label.setText(metrics.elidedText(text, Qt.TextElideMode.ElideRight, 130))
        self._update_select_all()

    def _update_select_all(self):
        count = len(self.result_table.get_selected_quotations())
        total = self.result_table.rowCount()
        state = Qt.CheckState.Unchecked
        if count:
            state = Qt.CheckState.Checked if count == total else Qt.CheckState.PartiallyChecked
        with QSignalBlocker(self.select_all):
            self.select_all.setCheckState(state)
        self.select_all.setEnabled(total > 0)

    def _select_all_rows(self, checked):
        if checked:
            self.result_table.selectAll()
        else:
            self.result_table.clearSelection()

    def _on_import(self):
        """导入"""
        dialog = ImportDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._refresh_data()

    def _on_export(self, checked=False, selected_only: bool = False):
        """导出"""
        quotations = (self.result_table.get_selected_quotations() if selected_only
                      else self.result_table.get_all_quotations())
        if not quotations:
            QMessageBox.warning(self, "警告", "请先选择报价记录" if selected_only else "没有数据可导出")
            return

        title = f"导出选中的 {len(quotations)} 条报价" if selected_only else f"导出全部 {len(quotations)} 条报价"
        file_path, _ = QFileDialog.getSaveFileName(
            self, title, f"报价记录_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "Excel文件 (*.xlsx)"
        )

        if file_path:
            if excel_service.export_to_excel(quotations, file_path):
                QMessageBox.information(self, "成功", f"已导出到: {file_path}")
            else:
                QMessageBox.warning(self, "失败", "导出失败")

    def _on_download_template(self):
        """下载导入模板"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存导入模板", "报价导入模板.xlsx",
            "Excel文件 (*.xlsx)"
        )

        if file_path:
            if excel_service.generate_template(file_path):
                QMessageBox.information(self, "成功", f"模板已保存到: {file_path}\n\n请按模板格式准备数据后导入。")
            else:
                QMessageBox.warning(self, "失败", "生成模板失败")

    def _on_add(self):
        """添加"""
        dialog = AddEditDialog(parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            quotation = dialog.get_quotation()
            db.insert(quotation)
            self._refresh_data()
            QMessageBox.information(self, "成功", "添加成功")

    def _on_edit(self, quotation=None):
        """编辑"""
        if not isinstance(quotation, Quotation):
            quotation = self.result_table.get_selected_quotation()
        if not quotation:
            QMessageBox.warning(self, "警告", "请先选择一条记录")
            return

        dialog = AddEditDialog(quotation, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_quotation = dialog.get_quotation()
            db.update(updated_quotation)
            self._refresh_data()
            QMessageBox.information(self, "成功", "更新成功")

    def _on_delete(self):
        """删除"""
        quotations = self.result_table.get_selected_quotations()
        if not quotations:
            QMessageBox.warning(self, "警告", "请先选择报价记录")
            return

        count = len(quotations)
        message = (f"确定要删除件号 {quotations[0].part_number} 的报价记录吗？"
                   if count == 1 else f"确定要删除选中的 {count} 条报价记录吗？")
        reply = QMessageBox.question(
            self, "确认删除", message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                deleted = db.delete_batch([quotation.id for quotation in quotations])
            except sqlite3.Error as error:
                QMessageBox.warning(self, "删除失败", f"删除未完成，数据已回滚。\n{error}")
                return
            self._refresh_data()
            self.status_bar.showMessage(f"已删除 {deleted} 条报价记录")

    def _refresh_data(self):
        """刷新数据"""
        self.query_panel._on_search()
        self._update_status()

    def _update_status(self):
        """更新状态栏"""
        total_count = db.count_records()
        self.summary_label.setText(f"全部报价  {total_count:,} 条")
        self.status_bar.showMessage(f"总计 {total_count} 条记录")


def run_app():
    """运行应用"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # 使用Fusion风格获得更好的跨平台外观

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
