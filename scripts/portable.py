"""Windows entry point. Only project data varies between exported applications."""
import decimal
import traceback
import sys
from pathlib import Path
import desktop

if __name__ == "__main__":
    try:
        desktop.main()
    except Exception as error:
        from PyQt5.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance() or QApplication([])
        dialog = QMessageBox(QMessageBox.Warning, 'Cell_Data_Fig', str(error))
        dialog.setDetailedText(traceback.format_exc())
        dialog.exec_()
        sys.exit(1)

