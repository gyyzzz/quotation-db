import os
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from src.utils import config
with tempfile.TemporaryDirectory() as bootstrap_dir:
    with patch.object(config, "DB_PATH", Path(bootstrap_dir) / "bootstrap.db"):
        from src.database.db_manager import DatabaseManager
        from src.database.models import Quotation
        from src.gui import main_window as gui
        from src.services.excel_service import ExcelService
        from src.services.merge_service import MergeService
        from src.services.quotation_service import QuotationService

from openpyxl import Workbook, load_workbook
from PyQt6.QtCore import Qt, QItemSelectionModel
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QAbstractItemView, QDialog, QMessageBox


class FunctionalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.db = DatabaseManager(str(self.root / "test.db"))
        self.excel = ExcelService()
        self.merge = MergeService(self.db, self.excel)
        self.service = QuotationService(self.db)
        for name, value in [("db", self.db), ("quotation_service", self.service)]:
            patcher = patch.object(gui, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.records = [
            Quotation(part_number="001", part_name_cn="Gear", supplier_name="A",
                      supplier_price=10, supplier_currency="CNY", my_price=15,
                      my_currency="USD", quote_date=datetime(2026, 12, 1)),
            Quotation(part_number="002", part_name_en="Bearing", supplier_name="B",
                      supplier_price=20, supplier_currency="USD", my_price=30,
                      my_currency="CNY", quote_date=datetime(2026, 12, 2)),
            Quotation(part_number="001", part_name_cn="Gear", supplier_name="A",
                      supplier_price=3, supplier_currency="USD", my_price=5,
                      my_currency="USD", quote_date=datetime(2026, 12, 3)),
        ]
        for record in self.records:
            record.id = self.db.insert(record)

    def window(self):
        window = gui.MainWindow()
        self.addCleanup(window.close)
        self.addCleanup(window.deleteLater)
        window.show()
        self.app.processEvents()
        return window

    def write_excel(self, name="input.xlsx", rows=None, headers=None):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(headers or ["件号", "供应商名称", "供应商报价"])
        for row in rows or []:
            sheet.append(row)
        path = self.root / name
        workbook.save(path)
        workbook.close()
        return str(path)

    @staticmethod
    def select_rows(table, rows):
        table.clearSelection()
        for row in rows:
            table.selectionModel().select(
                table.model().index(row, 0),
                QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
            )

    def test_model_and_database_roundtrip_keep_independent_currencies(self):
        record = self.db.query_by_part_number("001")[0]
        self.assertEqual((record.supplier_currency, record.my_currency), ("USD", "USD"))
        record.supplier_currency = "CNY"
        record.my_currency = "USD"
        self.db.update(record)
        result = self.db.query_by_part_number("001")[0]
        self.assertEqual((result.supplier_currency, result.my_currency), ("CNY", "USD"))
        self.assertEqual(Quotation.from_dict(result.to_dict()).to_dict(), result.to_dict())

    def test_legacy_database_migrates_currency_and_preserves_metadata(self):
        path = self.root / "legacy.db"
        connection = sqlite3.connect(path)
        try:
            connection.execute("""CREATE TABLE quotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, part_number TEXT NOT NULL,
                part_name_cn TEXT, part_name_en TEXT, customer_name TEXT,
                supplier_name TEXT NOT NULL, supplier_price REAL NOT NULL,
                my_price REAL, currency TEXT DEFAULT 'CNY', source_type TEXT,
                quote_date DATE, source_file TEXT, created_at TIMESTAMP,
                updated_at TIMESTAMP)""")
            connection.execute("INSERT INTO quotations VALUES (42,'001','','','C','S',12,18,'USD','OEM','2025-02-03','old.xlsx','2025-02-03 10:00:00','2025-02-04 10:00:00')")
            connection.execute("CREATE INDEX idx_customer_name ON quotations(customer_name)")
            connection.commit()
        finally:
            connection.close()
        migrated = DatabaseManager(str(path))
        record = migrated.query_by_part_number("001")[0]
        self.assertEqual((record.id, record.supplier_currency, record.my_currency), (42, "USD", "USD"))
        self.assertEqual(record.created_at, datetime(2025, 2, 3, 10))
        with migrated._get_connection() as connection:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(quotations)")}
            indexes = {row[1] for row in connection.execute("PRAGMA index_list(quotations)")}
        self.assertNotIn("currency", columns)
        self.assertIn("idx_customer_name", indexes)
        self.assertTrue(list(self.root.glob("legacy.db.currency-*.bak")))
        DatabaseManager(str(path))
        self.assertEqual(migrated.count_records(), 1)
        self.assertGreater(migrated.insert(Quotation(part_number="002", supplier_name="S",
                                                     supplier_price=1)), 42)

    def test_legacy_migration_rollback_preserves_original_on_error(self):
        path = self.root / "broken.db"
        connection = sqlite3.connect(path)
        try:
            connection.execute("CREATE TABLE quotations (id INTEGER PRIMARY KEY AUTOINCREMENT, currency TEXT)")
            connection.execute("INSERT INTO quotations (currency) VALUES ('USD')")
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(sqlite3.OperationalError):
            DatabaseManager(str(path))
        connection = sqlite3.connect(path)
        try:
            self.assertEqual(connection.execute("SELECT currency FROM quotations").fetchone()[0], "USD")
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name = 'quotations_currency_migration'").fetchone())
        finally:
            connection.close()

    def test_query_clear_then_query_again_and_enter(self):
        window = self.window()
        window.query_panel.part_number_input.setText("002")
        window.query_panel.search_btn.click()
        self.assertEqual(window.result_table.rowCount(), 1)
        window.query_panel.clear_btn.click()
        self.assertEqual(window.result_table.rowCount(), 3)
        window.query_panel.part_name_input.setText("Gear")
        QTest.keyClick(window.query_panel.part_name_input, Qt.Key.Key_Return)
        self.assertEqual(window.result_table.rowCount(), 2)

    def test_table_has_distinct_currency_columns_and_no_filter_combo(self):
        window = self.window()
        self.assertFalse(hasattr(window.query_panel, "currency_combo"))
        self.assertEqual(gui.ResultTable.HEADERS[5:9],
                         ["供应商报价", "供应商报价币种", "我的报价", "我的报价币种"])
        self.assertEqual(window.result_table.rowCount(), 3)
        self.assertEqual(window.result_table.item(0, 6).text(), "USD")

    def test_add_and_edit_form_has_two_currency_controls(self):
        dialog = gui.AddEditDialog(self.records[0])
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(hasattr(dialog, "currency_combo"))
        self.assertEqual(dialog.get_quotation().supplier_currency, "CNY")
        self.assertEqual(dialog.get_quotation().my_currency, "USD")
        dialog.supplier_currency_combo.setCurrentText("USD")
        dialog.my_currency_combo.setCurrentText("CNY")
        record = dialog.get_quotation()
        self.assertEqual((record.supplier_currency, record.my_currency), ("USD", "CNY"))

    def test_selected_export_contains_both_currency_columns(self):
        window = self.window()
        table = window.result_table
        table.selectRow(0)
        target = self.root / "selected.xlsx"
        with patch.object(gui.QFileDialog, "getSaveFileName", return_value=(str(target), "")), \
                patch.object(gui.QMessageBox, "information"):
            window.export_selected_btn.click()
        workbook = load_workbook(target)
        self.addCleanup(workbook.close)
        rows = list(workbook.active.values)
        self.assertEqual(rows[0][5:9], ("供应商报价", "供应商报价币种", "我的报价", "我的报价币种"))
        self.assertEqual(rows[1][6], "USD")
        self.assertEqual(rows[1][8], "USD")

    def test_excel_template_and_roundtrip_independent_currencies(self):
        target = self.root / "export.xlsx"
        self.assertTrue(self.excel.export_to_excel(self.records, str(target)))
        rows, errors = self.excel.read_excel(str(target))
        self.assertEqual(errors, [])
        converted = self.excel.row_to_quotation(rows[0])
        self.assertEqual((converted.supplier_currency, converted.my_currency), ("CNY", "USD"))
        template = self.root / "template.xlsx"
        self.assertTrue(self.excel.generate_template(str(template)))
        workbook = load_workbook(template)
        self.addCleanup(workbook.close)
        headers = [cell.value for cell in workbook.active[1]]
        self.assertIn("供应商报价币种", headers)
        self.assertIn("我的报价币种", headers)
        self.assertNotIn("币种", headers)

    def test_legacy_excel_currency_is_imported_to_both_new_fields(self):
        path = self.write_excel(rows=[["OLD", "S", 10, "USD"]],
                                headers=["件号", "供应商名称", "供应商报价", "币种"])
        rows, errors = self.excel.read_excel(path)
        self.assertEqual(errors, [])
        quotation = self.excel.row_to_quotation(rows[0])
        self.assertEqual((quotation.supplier_currency, quotation.my_currency), ("USD", "USD"))

    def test_import_same_amount_different_supplier_currency_is_distinct(self):
        headers = ["件号", "供应商名称", "供应商报价", "供应商报价币种", "我的报价", "我的报价币种"]
        path = self.write_excel(rows=[["N", "S", 10, "CNY", 15, "USD"],
                                      ["N", "S", 10, "USD", 15, "USD"]], headers=headers)
        result = self.merge.import_from_excel(path)
        self.assertEqual((result.inserted, result.skipped_same_price), (2, 0))
        imported = self.db.query_by_part_number("N")
        self.assertEqual({q.supplier_currency for q in imported}, {"CNY", "USD"})

    def test_import_dedup_accounts_for_my_price_and_currency(self):
        headers = ["件号", "供应商名称", "供应商报价", "供应商报价币种", "我的报价", "我的报价币种"]
        path = self.write_excel(rows=[["N", "S", 10, "CNY", 15, "USD"],
                                      ["N", "S", 10, "CNY", 15, "USD"],
                                      ["N", "S", 10, "CNY", 15, "CNY"]], headers=headers)
        preview = self.merge.preview_import(path)
        self.assertEqual(preview["stats"], {"new": 1, "same_price": 1, "price_changed": 1})
        result = self.merge.import_from_excel(path)
        self.assertEqual((result.inserted, result.skipped_same_price, result.updated), (1, 1, 1))

    def test_import_rejects_invalid_currency_per_field(self):
        headers = ["件号", "供应商名称", "供应商报价", "供应商报价币种", "我的报价币种"]
        path = self.write_excel(rows=[["N", "S", 10, "EUR", "CNY"]], headers=headers)
        rows, errors = self.excel.read_excel(path)
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("供应商报价币种", errors[0])

    def test_batch_export_and_delete_selection(self):
        window = self.window()
        self.select_rows(window.result_table, [0, 2])
        self.assertFalse(window.edit_btn.isEnabled())
        self.assertTrue(window.export_selected_btn.isEnabled())
        with patch.object(gui.QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            window.delete_btn.click()
        self.assertEqual(self.db.count_records(), 1)

    def test_batch_delete_rolls_back_on_failure(self):
        ids = [q.id for q in self.db.query_all()]
        with self.db._get_connection() as connection:
            connection.execute(f"CREATE TRIGGER fail_delete BEFORE DELETE ON quotations WHEN OLD.id = {ids[1]} BEGIN SELECT RAISE(ABORT, 'locked'); END")
            connection.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.delete_batch(ids)
        self.assertEqual(self.db.count_records(), 3)

    def test_missing_date_and_zero_my_price_are_preserved(self):
        record = Quotation(part_number="X", supplier_name="A", supplier_price=1,
                           my_price=0, supplier_currency="USD", my_currency="CNY")
        dialog = gui.AddEditDialog(record)
        self.addCleanup(dialog.deleteLater)
        restored = dialog.get_quotation()
        self.assertIsNone(restored.quote_date)
        self.assertEqual(restored.my_price, 0)
        self.assertEqual((restored.supplier_currency, restored.my_currency), ("USD", "CNY"))

    def test_table_is_read_only_and_history_shows_both_currencies(self):
        window = self.window()
        self.assertEqual(window.result_table.editTriggers(), QAbstractItemView.EditTrigger.NoEditTriggers)
        window.result_table.selectRow(0)
        text = window.history_panel.toPlainText()
        self.assertIn("10.00 CNY", text)
        self.assertIn("15.00 USD", text)

    def test_combined_query_and_clear_result_does_not_truncate(self):
        self.assertEqual(self.service.search("001", "Bearing"), [])
        self.assertEqual(len(self.service.search(" 001 ", " Gear ")), 2)
        self.db.insert_batch([Quotation(part_number=f"B-{i}", supplier_name="A", supplier_price=1)
                              for i in range(1002)])
        window = self.window()
        panel = window.query_panel
        panel.part_number_input.setText("001")
        panel.search_btn.click()
        panel.clear_btn.click()
        self.assertEqual(window.result_table.rowCount(), 1005)
        self.assertTrue(panel.search_btn.isEnabled())

    def test_cancel_batch_delete_preserves_data_and_selection(self):
        window = self.window()
        window.result_table.selectAll()
        with patch.object(gui.QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            window.delete_btn.click()
        self.assertEqual(self.db.count_records(), 3)
        self.assertEqual(len(window.result_table.get_selected_quotations()), 3)

    def test_select_all_partial_and_search_resets_actions(self):
        window = self.window()
        window.result_table.selectRow(0)
        self.assertEqual(window.select_all.checkState(), Qt.CheckState.PartiallyChecked)
        window.select_all.click()
        self.assertEqual(len(window.result_table.get_selected_quotations()), 3)
        window.query_panel.part_number_input.setText("missing")
        window.query_panel.search_btn.click()
        self.assertEqual(window.select_all.checkState(), Qt.CheckState.Unchecked)
        self.assertFalse(window.select_all.isEnabled())
        self.assertFalse(window.export_selected_btn.isEnabled())
        self.assertEqual(window.history_panel.toPlainText(), "")

    def test_export_all_ignores_selection_and_cancel_selected_export(self):
        window = self.window()
        window.result_table.selectRow(0)
        with patch.object(gui.QFileDialog, "getSaveFileName", return_value=("", "")), \
                patch.object(gui.excel_service, "export_to_excel") as export:
            window.export_selected_btn.click()
        export.assert_not_called()
        self.assertEqual(len(window.result_table.get_selected_quotations()), 1)
        with patch.object(gui.QFileDialog, "getSaveFileName", return_value=("example.xlsx", "")), \
                patch.object(gui.QMessageBox, "information"), \
                patch.object(gui.excel_service, "export_to_excel", return_value=True) as export:
            window.export_btn.click()
        self.assertEqual(len(export.call_args.args[0]), 3)

    def test_multi_file_preview_matches_import_and_carries_pending_rows(self):
        first = self.write_excel("first.xlsx", [["NEW", "A", 10]])
        second = self.write_excel("second.xlsx", [["NEW", "A", 10], ["NEW", "A", 12]])
        previews = self.merge.preview_multiple_files([first, second])
        self.assertEqual(previews[1]["stats"],
                         {"new": 0, "same_price": 1, "price_changed": 1})
        self.assertEqual(self.db.count_records(), 3)
        summary = self.merge.import_multiple_files([first, second])["summary"]
        self.assertEqual((summary["total_inserted"], summary["total_skipped"],
                          summary["total_updated"]), (1, 1, 1))

    def test_invalid_optional_amount_and_date_skip_only_bad_rows(self):
        path = self.write_excel(rows=[["BAD", "A", 1, "oops", "2026-12-10"],
                                      ["DATE", "A", 1, 2, "invalid"],
                                      ["GOOD", "A", 1, 0, "2026-12-10"]],
                                headers=["件号", "供应商名称", "供应商报价", "我的报价", "报价日期"])
        rows, errors = self.excel.read_excel(path)
        self.assertEqual([row["件号"] for row in rows], ["GOOD"])
        self.assertEqual(len(errors), 2)
        self.assertEqual(rows[0]["我的报价"], 0)

    def test_bulk_delete_handles_large_list_and_missing_ids(self):
        ids = [q.id for q in self.db.search()]
        self.assertEqual(self.db.delete_batch(ids + ids + [-1]), 3)
        self.assertEqual(self.db.count_records(), 0)
        self.db.insert_batch([Quotation(part_number=f"L-{i}", supplier_name="A", supplier_price=1)
                              for i in range(1100)])
        self.assertEqual(self.db.delete_batch([q.id for q in self.db.search()]), 1100)

    def test_edit_keeps_search_and_saves_both_currencies(self):
        window = self.window()
        window.query_panel.part_number_input.setText("002")
        window.query_panel.search_btn.click()
        window.result_table.selectRow(0)

        def edit_dialog(dialog):
            dialog.supplier_currency_combo.setCurrentText("CNY")
            dialog.my_currency_combo.setCurrentText("USD")
            dialog.supplier_price_spin.setValue(42)
            return QDialog.DialogCode.Accepted

        with patch.object(gui.AddEditDialog, "exec", edit_dialog), \
                patch.object(gui.QMessageBox, "information"):
            window.edit_btn.click()
        updated = self.db.query_by_part_number("002")[0]
        self.assertEqual((updated.supplier_currency, updated.my_currency), ("CNY", "USD"))
        self.assertEqual(updated.supplier_price, 42)
        self.assertEqual(window.result_table.rowCount(), 1)

    def test_import_dialog_has_no_unified_currency_picker(self):
        dialog = gui.ImportDialog()
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(hasattr(dialog, "currency_combo"))


if __name__ == "__main__":
    unittest.main()
