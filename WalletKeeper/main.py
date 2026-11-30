import sys
import traceback
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFont
from database import Database, DbError
from ui import MainWindow
from utils import PathHelper


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    paths = PathHelper()
    db = Database(paths.db_path())
    try:
        db.connect()
    except DbError as e:
        QMessageBox.critical(None, "Ошибка БД", str(e))
        return 1
    try:
        win = MainWindow(db, paths)
        win.show()
        code = app.exec()
    except Exception as e:
        traceback.print_exc()
        QMessageBox.critical(None, "Фатальная ошибка", f"{e}\n\nСмотри консоль")
        code = 1
    finally:
        db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())