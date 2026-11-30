import csv
import datetime as dt
from utils import MoneyFormatter


class ReportBuilder:
    def __init__(self, db):
        self.db = db

    def monthly_text(self, year, month):
        start = dt.date(year, month, 1)
        end = dt.date(year, 12, 31) if month == 12 else dt.date(year, month + 1, 1) - dt.timedelta(days=1)
        data = self.db.get_transactions(start, end)
        exps = [t for t in data if t["kind"] == "expense"]
        incs = [t for t in data if t["kind"] == "income"]
        lines = ["=" * 50, f"Отчёт за {month:02d}.{year}", "=" * 50,
                 f"Доходы : {MoneyFormatter.fmt(sum(t['amount'] for t in incs))}",
                 f"Расходы: {MoneyFormatter.fmt(sum(t['amount'] for t in exps))}"]
        bal = sum(t["amount"] for t in incs) - sum(t["amount"] for t in exps)
        lines.append(f"Баланс : {MoneyFormatter.fmt(bal)}")
        lines.append("")
        lines.append("--- Расходы по категориям ---")
        by_cat = {}
        for t in exps:
            by_cat[t["cat"]] = by_cat.get(t["cat"], 0) + t["amount"]
        for name, total in sorted(by_cat.items(), key=lambda x: -x[1]):
            lines.append(f"  {name:<20} {MoneyFormatter.fmt(total):>15}")
        lines.append("")
        lines.append("--- Последние 20 операций ---")
        for t in data[:20]:
            sign = "−" if t["kind"] == "expense" else "+"
            lines.append(f"{t['date']} {sign}{t['amount']:>10.2f}  {t['cat']:<15} {t['comment']}")
        return "\n".join(lines)

    def export_csv(self, path, start=None, end=None):
        data = self.db.get_transactions(start, end)
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["date", "kind", "category", "amount", "comment"])
                for t in data:
                    writer.writerow([t["date"], t["kind"], t["cat"],
                                     f"{t['amount']:.2f}", t["comment"]])
            self.db.log(f"Экспорт CSV: {path} ({len(data)} записей)")
            return len(data)
        except OSError as e:
            raise OSError(f"Не удалось сохранить CSV: {e}")