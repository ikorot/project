import sqlite3
import datetime as dt
from models import Category, Transaction


class DbError(Exception):
    pass


class Database:
    def __init__(self, path):
        self.path = path
        self.conn = None

    def connect(self):
        try:
            self.conn = sqlite3.connect(self.path)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
            self._init_schema()
        except sqlite3.Error as e:
            raise DbError(f"Не удалось подключиться к БД: {e}")

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def _init_schema(self):
        cur = self.conn.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS categories(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL CHECK(kind IN ('expense','income'))
        );
        CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL CHECK(amount >= 0),
            category_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            comment TEXT DEFAULT '',
            FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS budgets(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            limit_amount REAL NOT NULL,
            month TEXT NOT NULL,
            UNIQUE(category_id, month),
            FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS log(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            action TEXT NOT NULL
        );
        """)
        self.conn.commit()
        self._seed_defaults()

    def _seed_defaults(self):
        cur = self.conn.execute("SELECT COUNT(*) AS n FROM categories")
        if cur.fetchone()["n"] == 0:
            defaults = [
                ("Продукты", "expense"), ("Транспорт", "expense"),
                ("Развлечения", "expense"), ("Жильё", "expense"),
                ("Здоровье", "expense"), ("Зарплата", "income"),
                ("Фриланс", "income"),
            ]
            self.conn.executemany("INSERT INTO categories(name, kind) VALUES(?,?)", defaults)
            self.conn.commit()

    def log(self, action):
        try:
            self.conn.execute("INSERT INTO log(ts, action) VALUES(?,?)",
                              (dt.datetime.now().isoformat(timespec="seconds"), action))
            self.conn.commit()
        except sqlite3.Error as e:
            print(f"[log] {e}")

    def get_logs(self, limit=200):
        cur = self.conn.execute("SELECT ts, action FROM log ORDER BY id DESC LIMIT ?", (limit,))
        return [(r["ts"], r["action"]) for r in cur.fetchall()]

    def get_categories(self, kind=None):
        if kind:
            cur = self.conn.execute("SELECT * FROM categories WHERE kind=? ORDER BY name", (kind,))
        else:
            cur = self.conn.execute("SELECT * FROM categories ORDER BY name")
        return [Category(r["name"], r["kind"], r["id"]) for r in cur.fetchall()]

    def add_category(self, name, kind):
        try:
            cur = self.conn.execute("INSERT INTO categories(name, kind) VALUES(?,?)", (name, kind))
            self.conn.commit()
            self.log(f"Добавлена категория {name} ({kind})")
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise DbError(f"Категория '{name}' уже существует")

    def add_transaction(self, tr):
        cur = self.conn.execute(
            "INSERT INTO transactions(amount, category_id, date, comment) VALUES(?,?,?,?)",
            tr.to_tuple())
        self.conn.commit()
        tr.id = cur.lastrowid
        self.log(f"Операция: {tr.amount:.2f} cat#{tr.cat_id} {tr.date}")
        return tr.id

    def upd_transaction(self, tr):
        self.conn.execute(
            "UPDATE transactions SET amount=?, category_id=?, date=?, comment=? WHERE id=?",
            (*tr.to_tuple(), tr.id))
        self.conn.commit()
        self.log(f"Изменена операция #{tr.id}")

    def del_transaction(self, tr_id):
        self.conn.execute("DELETE FROM transactions WHERE id=?", (tr_id,))
        self.conn.commit()
        self.log(f"Удалена операция #{tr_id}")

    def get_transactions(self, start=None, end=None, kind=None):
        q = ("SELECT t.*, c.name AS cat_name, c.kind AS cat_kind "
             "FROM transactions t JOIN categories c ON c.id=t.category_id WHERE 1=1")
        p = []
        if start:
            q += " AND t.date >= ?"; p.append(start.isoformat())
        if end:
            q += " AND t.date <= ?"; p.append(end.isoformat())
        if kind:
            q += " AND c.kind = ?"; p.append(kind)
        q += " ORDER BY t.date DESC, t.id DESC"
        cur = self.conn.execute(q, p)
        return [{
            "id": r["id"], "amount": r["amount"], "cat_id": r["category_id"],
            "cat": r["cat_name"], "kind": r["cat_kind"],
            "date": r["date"], "comment": r["comment"],
        } for r in cur.fetchall()]

    def sum_by_cat(self, start, end, kind="expense"):
        cur = self.conn.execute(
            "SELECT c.name AS name, SUM(t.amount) AS total "
            "FROM transactions t JOIN categories c ON c.id=t.category_id "
            "WHERE c.kind=? AND t.date BETWEEN ? AND ? "
            "GROUP BY c.id ORDER BY total DESC",
            (kind, start.isoformat(), end.isoformat()))
        return [(r["name"], r["total"]) for r in cur.fetchall()]

    def sum_by_bud(self, month):
        cur = self.conn.execute(
            "SELECT c.id AS cat_id, SUM(t.amount) AS spent "
            "FROM transactions t JOIN categories c ON c.id=t.category_id "
            "WHERE c.kind='expense' AND t.date BETWEEN ? AND ? GROUP BY c.id",
            (f"{month}-01", f"{month}-31"))
        return {r["cat_id"]: r["spent"] for r in cur.fetchall()}

    def get_budgets(self, month):
        cur = self.conn.execute(
            "SELECT b.*, c.name FROM budgets b JOIN categories c ON c.id=b.category_id "
            "WHERE b.month=?", (month,))
        return [dict(r) for r in cur.fetchall()]

    def set_budget(self, cat_id, month, limit):
        self.conn.execute(
            "INSERT INTO budgets(category_id, month, limit_amount) VALUES(?,?,?) "
            "ON CONFLICT(category_id, month) DO UPDATE SET limit_amount=excluded.limit_amount",
            (cat_id, month, limit))
        self.conn.commit()
        self.log(f"Бюджет cat#{cat_id} {month} = {limit}")