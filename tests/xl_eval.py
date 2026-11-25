"""A tiny evaluator for the formulas ``mis_pack`` writes (SUM over a range, + - * /, ROUND, IF, references across sheets).

LibreOffice is not assumed to be installed, so the tests recalculate the workbook here and compare with the statements. It supports
exactly the formula shapes the pack uses and raises on anything else, so a new kind of formula cannot slip through unchecked.
"""

import re

from openpyxl.utils import column_index_from_string

_REF = r"(?:'([^']+)'!)?\$?([A-Z]{1,3})\$?(\d+)"
_RANGE = re.compile(r"SUM\(" + _REF + r":\$?([A-Z]{1,3})\$?(\d+)\)")
_CELL = re.compile(_REF)


class Book:
    def __init__(self, wb):
        self.wb, self.cache = wb, {}

    def value(self, sheet: str, col: str, row: int):
        key = (sheet, col, row)
        if key in self.cache:
            return self.cache[key]
        cell = self.wb[sheet][f"{col}{row}"]
        v = cell.value
        if cell.data_type == "f" and isinstance(v, str) and v.startswith("="):
            v = self.evaluate(sheet, v[1:])
        self.cache[key] = v
        return v

    def number(self, sheet, col, row):
        v = self.value(sheet, col, row)
        return float(v) if isinstance(v, (int, float)) else 0.0

    def evaluate(self, sheet: str, expr: str):
        def rng(m):
            sh = m.group(1) or sheet
            c1, r1, c2, r2 = m.group(2), int(m.group(3)), m.group(4), int(m.group(5))
            total = 0.0
            for r in range(r1, r2 + 1):
                for c in range(column_index_from_string(c1), column_index_from_string(c2) + 1):
                    total += self.number(sh, _letters(c), r)
            return repr(total)
        expr = _RANGE.sub(rng, expr)
        expr = _CELL.sub(lambda m: repr(self.number(m.group(1) or sheet, m.group(2), int(m.group(3)))), expr)
        expr = re.sub(r"(?<![<>!=])=(?!=)", "==", expr)
        if re.search(r"[A-Za-z_]{2,}", re.sub(r"\b(ROUND|IF)\b", "", expr).replace('""', "")):
            raise ValueError(f"unsupported formula: {expr}")
        try:
            return eval(expr, {"__builtins__": {}}, {"ROUND": lambda x, n: round(x, int(n)), "IF": lambda c, a, b: a if c else b})
        except ZeroDivisionError:
            return ""


def _letters(n: int) -> str:
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out
