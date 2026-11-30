import os
import csv
import random
import shutil
import datetime as dt


class PathHelper:
    def __init__(self, base_dir=None):
        if base_dir is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, "data")
        self.export_dir = os.path.join(base_dir, "exports")
        for d in (self.data_dir, self.export_dir):
            if not os.path.isdir(d):
                try:
                    os.makedirs(d)
                except OSError as e:
                    print(f"[PathHelper] {d}: {e}")

    def db_path(self):
        return os.path.join(self.data_dir, "wallet.db")

    def export_path(self, name):
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = "".join(c for c in name if c.isalnum() or c in "._- ")
        return os.path.join(self.export_dir, f"{safe}_{ts}.csv")


class MoneyFormatter:
    @staticmethod
    def fmt(amount, currency="₽"):
        try:
            return f"{float(amount):,.2f} {currency}".replace(",", " ")
        except (TypeError, ValueError):
            return f"0.00 {currency}"


class ColorPalette:
    _BASE = [
        "#e6194B", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
        "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
    ]

    @classmethod
    def color_for(cls, key):
        return cls._BASE[abs(hash(key)) % len(cls._BASE)]


class Validator:
    @staticmethod
    def parse_amount(text):
        try:
            t = str(text).replace(" ", "").replace(",", ".")
            value = float(t)
            if value < 0:
                raise ValueError("Сумма < 0")
            return round(value, 2)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Некорректная сумма: {text} ({e})")


class IdGenerator:
    _counter = 0

    @classmethod
    def next(cls):
        cls._counter += 1
        return f"T{cls._counter:06d}-{random.randint(1000, 9999)}"