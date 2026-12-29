"""數字寫成文字的共用規則:不寫「-0」,範圍裡有負數時不用橫線。"""

from __future__ import annotations


def num(value: float, digits: int = 0) -> str:
    """四捨五入到指定的小數位。-0.3 寫成「0」,不寫「-0」。"""
    text = f"{value:.{digits}f}"
    return text[1:] if text[0] == "-" and not float(text) else text


def signed(value: float, digits: int = 1) -> str:
    """帶正負號的數字;四捨五入後是零就不帶符號。"""
    text = f"{value:+.{digits}f}"
    return text if float(text) else text[1:]


def span(low: float, high: float, digits: int = 0) -> str:
    """範圍:「14–18」。有負數時寫成「-6~-4」,因為「-6–-4」的橫線和負號分不清楚。"""
    a, b = num(low, digits), num(high, digits)
    return f"{a}~{b}" if "-" in a + b else f"{a}–{b}"
