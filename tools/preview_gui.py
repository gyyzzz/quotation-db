"""Render the actual Qt UI with disposable example data for visual review."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils import config


def main():
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/images")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        with patch.object(config, "DB_PATH", Path(directory) / "preview.db"):
            from PyQt6.QtWidgets import QApplication
            from src.gui import main_window as gui

            app = QApplication.instance() or QApplication([])
            app.setStyle("Fusion")
            fixture = Path(__file__).resolve().parents[1] / "测试报价单.xlsx"
            if fixture.exists():
                gui.merge_service.import_from_excel(str(fixture))
                records = gui.db.search()
                if records:
                    record = records[0]
                    record.my_currency = "USD"
                    gui.db.update(record)
            window = gui.MainWindow()
            window.show()
            for width, height in [(1440, 900), (1000, 680)]:
                window.resize(width, height)
                app.processEvents()
                window.result_table.selectRow(0)
                app.processEvents()
                target = output / f"workspace-{width}.png"
                assert window.grab().save(str(target))
                print(target)

            window.result_table.selectAll()
            app.processEvents()
            assert window.grab().save(str(output / "workspace-multiselect.png"))

            window.query_panel.part_number_input.setText("NO-MATCH")
            window.query_panel.search_btn.click()
            app.processEvents()
            assert window.grab().save(str(output / "workspace-empty.png"))
            for name, dialog in [("edit-dialog", gui.AddEditDialog()),
                                  ("import-dialog", gui.ImportDialog())]:
                dialog.show()
                app.processEvents()
                assert dialog.grab().save(str(output / f"{name}.png"))
                dialog.close()
            window.close()


if __name__ == "__main__":
    main()
