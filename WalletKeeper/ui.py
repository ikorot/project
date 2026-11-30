import datetime as dt
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QLabel,
    QFileDialog, QComboBox, QDateEdit, QToolBar, QListWidget,
    QHeaderView, QAbstractItemView, QDialog, QFormLayout, QLineEdit,
    QDialogButtonBox, QDoubleSpinBox
)
from PyQt6.QtCore import QDate
from PyQt6.QtGui import QAction

from database import DbError
from models import Transaction
from charts import PieChart
from reports import ReportBuilder
from utils import MoneyFormatter, Validator


class TransactionDialog(QDialog):
    def __init__(self, cats, parent=None, tr=None):
        super().__init__(parent)
        self.setWindowTitle("Операция")
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.amt = QLineEdit()
        self.amt.setPlaceholderText("например 250.50")
        self.cat = QComboBox()
        for c in cats:
            self.cat.addItem(f"{c.name} ({c.kind})", c.id)
        self.dt = QDateEdit()
        self.dt.setCalendarPopup(True)
        self.dt.setDate(QDate.currentDate())
        self.dt.setDisplayFormat("yyyy-MM-dd")
        self.note = QLineEdit()
        form.addRow("Сумма:", self.amt)
        form.addRow("Категория:", self.cat)
        form.addRow("Дата:", self.dt)
        form.addRow("Комментарий:", self.note)
        lay.addLayout(form)
        if tr:
            self.amt.setText(str(tr["amount"]))
            i = self.cat.findData(tr["cat_id"])
            if i >= 0:
                self.cat.setCurrentIndex(i)
            d = dt.date.fromisoformat(tr["date"])
            self.dt.setDate(QDate(d.year, d.month, d.day))
            self.note.setText(tr["comment"])
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._check)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _check(self):
        try:
            Validator.parse_amount(self.amt.text())
        except ValueError as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return
        self.accept()

    def values(self):
        a = Validator.parse_amount(self.amt.text())
        c = self.cat.currentData()
        q = self.dt.date()
        return a, c, dt.date(q.year(), q.month(), q.day()), self.note.text().strip()


class BudgetDialog(QDialog):
    def __init__(self, cats, month, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Бюджет")
        form = QFormLayout(self)
        self.cat = QComboBox()
        for c in cats:
            if c.kind == "expense":
                self.cat.addItem(c.name, c.id)
        self.amt = QDoubleSpinBox()
        self.amt.setMaximum(10_000_000)
        self.amt.setDecimals(2)
        form.addRow("Категория:", self.cat)
        form.addRow("Лимит:", self.amt)
        form.addRow(QLabel(f"Месяц: {month}"))
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def values(self):
        return self.cat.currentData(), self.amt.value()


class MainWindow(QMainWindow):
    def __init__(self, db, paths):
        super().__init__()
        self.db = db
        self.paths = paths
        self.rep = ReportBuilder(db)
        self.setWindowTitle("WalletKeeper")
        self.resize(1050, 680)
        self._build_tb()
        self._build_ui()
        self.reload()

    def _build_tb(self):
        tb = QToolBar("Главная")
        self.addToolBar(tb)
        for text, slot in [
            ("➕ Операция", self.add_tr),
            ("🎯 Бюджет", self.set_bud),
            ("💾 Экспорт CSV", self.exp_csv),
            ("📄 Отчёт TXT", self.exp_txt),
        ]:
            a = QAction(text, self)
            a.triggered.connect(slot)
            tb.addAction(a)

    def _build_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.t1 = QWidget(); self.tabs.addTab(self.t1, "Операции")
        self.t2 = QWidget(); self.tabs.addTab(self.t2, "Аналитика")
        self.t3 = QWidget(); self.tabs.addTab(self.t3, "Бюджеты")
        self.t4 = QWidget(); self.tabs.addTab(self.t4, "Журнал")
        self._tab_tr()
        self._tab_stats()
        self._tab_bud()
        self._tab_log()

    def _tab_tr(self):
        lay = QVBoxLayout(self.t1)
        top = QHBoxLayout()
        top.addWidget(QLabel("С:"))
        self.d1 = QDateEdit(QDate.currentDate().addMonths(-1))
        self.d1.setCalendarPopup(True); self.d1.setDisplayFormat("yyyy-MM-dd")
        top.addWidget(self.d1)
        top.addWidget(QLabel("По:"))
        self.d2 = QDateEdit(QDate.currentDate())
        self.d2.setCalendarPopup(True); self.d2.setDisplayFormat("yyyy-MM-dd")
        top.addWidget(self.d2)
        self.ftype = QComboBox()
        self.ftype.addItem("Все", None)
        self.ftype.addItem("Расходы", "expense")
        self.ftype.addItem("Доходы", "income")
        top.addWidget(self.ftype)
        b = QPushButton("Применить"); b.clicked.connect(self.reload_tr)
        top.addWidget(b)
        b = QPushButton("Удалить"); b.clicked.connect(self.del_tr)
        top.addWidget(b)
        top.addStretch(1)
        lay.addLayout(top)
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(5)
        self.tbl.setHorizontalHeaderLabels(["ID", "Дата", "Категория", "Сумма", "Комментарий"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.cellDoubleClicked.connect(self.edit_tr)
        lay.addWidget(self.tbl)
        self.sum = QLabel("—")
        lay.addWidget(self.sum)

    def _tab_stats(self):
        lay = QVBoxLayout(self.t2)
        top = QHBoxLayout()
        top.addWidget(QLabel("Год:"))
        self.yr = QComboBox()
        c = dt.date.today().year
        for y in range(c - 3, c + 2):
            self.yr.addItem(str(y))
        self.yr.setCurrentText(str(c))
        top.addWidget(self.yr)
        b = QPushButton("Обновить"); b.clicked.connect(self.reload_stats)
        top.addWidget(b)
        top.addStretch(1)
        lay.addLayout(top)
        self.pie = PieChart()
        lay.addWidget(self.pie, 1)

    def _tab_bud(self):
        lay = QVBoxLayout(self.t3)
        top = QHBoxLayout()
        self.bm = QDateEdit(QDate.currentDate())
        self.bm.setDisplayFormat("yyyy-MM")
        top.addWidget(QLabel("Месяц:"))
        top.addWidget(self.bm)
        b = QPushButton("Показать"); b.clicked.connect(self.reload_bud)
        top.addWidget(b)
        top.addStretch(1)
        lay.addLayout(top)
        self.btbl = QTableWidget()
        self.btbl.setColumnCount(4)
        self.btbl.setHorizontalHeaderLabels(["Категория", "Лимит", "Потрачено", "Статус"])
        self.btbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.btbl)

    def _tab_log(self):
        lay = QVBoxLayout(self.t4)
        b = QPushButton("Обновить журнал"); b.clicked.connect(self.reload_log)
        lay.addWidget(b)
        self.log = QListWidget()
        lay.addWidget(self.log)

    def reload(self):
        self.reload_tr()
        self.reload_stats()
        self.reload_bud()
        self.reload_log()

    def _filters(self):
        a = self.d1.date(); b = self.d2.date()
        return dt.date(a.year(), a.month(), a.day()), dt.date(b.year(), b.month(), b.day())

    def reload_tr(self):
        try:
            s, e = self._filters()
            rows = self.db.get_transactions(s, e, self.ftype.currentData())
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))
            return
        self.tbl.setRowCount(0)
        tot_exp = tot_inc = 0.0
        for r in rows:
            i = self.tbl.rowCount()
            self.tbl.insertRow(i)
            self.tbl.setItem(i, 0, QTableWidgetItem(str(r["id"])))
            self.tbl.setItem(i, 1, QTableWidgetItem(r["date"]))
            self.tbl.setItem(i, 2, QTableWidgetItem(r["cat"]))
            sg = "−" if r["kind"] == "expense" else "+"
            self.tbl.setItem(i, 3, QTableWidgetItem(f"{sg}{r['amount']:.2f}"))
            self.tbl.setItem(i, 4, QTableWidgetItem(r["comment"]))
            if r["kind"] == "expense":
                tot_exp += r["amount"]
            else:
                tot_inc += r["amount"]
        self.sum.setText(
            f"Расходы: {MoneyFormatter.fmt(tot_exp)} | "
            f"Доходы: {MoneyFormatter.fmt(tot_inc)} | "
            f"Баланс: {MoneyFormatter.fmt(tot_inc - tot_exp)}")

    def reload_stats(self):
        try:
            y = int(self.yr.currentText())
            data = self.db.sum_by_cat(dt.date(y, 1, 1), dt.date(y, 12, 31), "expense")
            self.pie.set_data(data)
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))

    def reload_bud(self):
        q = self.bm.date()
        m = f"{q.year()}-{q.month():02d}"
        try:
            buds = self.db.get_budgets(m)
            usage = self.db.sum_by_bud(m)
        except Exception as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))
            return
        self.btbl.setRowCount(0)
        for b in buds:
            sp = usage.get(b["category_id"], 0) or 0
            i = self.btbl.rowCount()
            self.btbl.insertRow(i)
            self.btbl.setItem(i, 0, QTableWidgetItem(b["name"]))
            self.btbl.setItem(i, 1, QTableWidgetItem(f"{b['limit_amount']:.2f}"))
            self.btbl.setItem(i, 2, QTableWidgetItem(f"{sp:.2f}"))
            st = "⚠ ПРЕВЫШЕН" if sp > b["limit_amount"] else "OK"
            self.btbl.setItem(i, 3, QTableWidgetItem(st))

    def reload_log(self):
        self.log.clear()
        for ts, act in self.db.get_logs(200):
            self.log.addItem(f"{ts}  —  {act}")

    def add_tr(self):
        cats = self.db.get_categories()
        if not cats:
            QMessageBox.warning(self, "Нет категорий", "Сначала создайте категорию")
            return
        d = TransactionDialog(cats, self)
        if d.exec():
            a, c, dt_, n = d.values()
            try:
                self.db.add_transaction(Transaction(a, c, dt_, n))
                self.reload()
            except DbError as ex:
                QMessageBox.critical(self, "Ошибка БД", str(ex))

    def edit_tr(self, row, col):
        it = self.tbl.item(row, 0)
        if not it:
            return
        tid = int(it.text())
        tr = next((t for t in self.db.get_transactions() if t["id"] == tid), None)
        if not tr:
            return
        d = TransactionDialog(self.db.get_categories(), self, tr=tr)
        if d.exec():
            a, c, dt_, n = d.values()
            self.db.upd_transaction(Transaction(a, c, dt_, n, id_=tid))
            self.reload()

    def del_tr(self):
        rows = self.tbl.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Инфо", "Выберите операцию")
            return
        if QMessageBox.question(self, "Удаление",
                                f"Удалить {len(rows)} записей?") != QMessageBox.StandardButton.Yes:
            return
        for r in rows:
            self.db.del_transaction(int(self.tbl.item(r.row(), 0).text()))
        self.reload()

    def set_bud(self):
        q = self.bm.date()
        m = f"{q.year()}-{q.month():02d}"
        d = BudgetDialog(self.db.get_categories(), m, self)
        if d.exec():
            c, lim = d.values()
            self.db.set_budget(c, m, lim)
            self.reload_bud()

    def exp_csv(self):
        p, _ = QFileDialog.getSaveFileName(
            self, "Экспорт CSV", self.paths.export_path("transactions"), "CSV (*.csv)")
        if not p:
            return
        try:
            n = self.rep.export_csv(p)
            QMessageBox.information(self, "Готово", f"Экспортировано {n} записей:\n{p}")
        except OSError as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))

    def exp_txt(self):
        p, _ = QFileDialog.getSaveFileName(
            self, "Отчёт", self.paths.export_path("report")[:-4] + ".txt", "Text (*.txt)")
        if not p:
            return
        try:
            t = dt.date.today()
            txt = self.rep.monthly_text(t.year, t.month)
            with open(p, "w", encoding="utf-8") as f:
                f.write(txt)
            self.db.log(f"Отчёт сохранён: {p}")
            QMessageBox.information(self, "Готово", f"Отчёт сохранён:\n{p}")
        except OSError as ex:
            QMessageBox.critical(self, "Ошибка", str(ex))