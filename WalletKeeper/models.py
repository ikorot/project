import datetime as dt
from utils import ColorPalette


class BaseEntity:
    def __init__(self, id_=None):
        self.id = id_

    def __repr__(self):
        return f"<{self.__class__.__name__} id={self.id}>"


class Category(BaseEntity):
    KIND_EXPENSE = "expense"
    KIND_INCOME = "income"

    def __init__(self, name, kind=KIND_EXPENSE, id_=None):
        super().__init__(id_)
        self.name = name
        self.kind = kind

    @property
    def color(self):
        return ColorPalette.color_for(self.name)

    def __str__(self):
        mark = "−" if self.kind == self.KIND_EXPENSE else "+"
        return f"{mark} {self.name}"


class Transaction(BaseEntity):
    def __init__(self, amount, cat_id, date=None, comment="", id_=None):
        super().__init__(id_)
        self.amount = float(amount)
        self.cat_id = int(cat_id)
        self.date = date or dt.date.today()
        self.comment = comment or ""

    def to_tuple(self):
        return (self.amount, self.cat_id, self.date.isoformat(), self.comment)

    def __str__(self):
        return f"{self.date} | {self.amount:.2f} | cat#{self.cat_id} | {self.comment}"


class Budget(BaseEntity):
    def __init__(self, cat_id, limit, month, id_=None):
        super().__init__(id_)
        self.cat_id = int(cat_id)
        self.limit = float(limit)
        self.month = month

    def __str__(self):
        return f"Бюджет cat#{self.cat_id} = {self.limit:.2f} ({self.month})"