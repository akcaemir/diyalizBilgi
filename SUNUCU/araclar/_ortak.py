# -*- coding: utf-8 -*-
"""araclar/ betikleri için ortak ayarlar: proje kökü ve ana veritabanı yolu."""
import os
import sqlite3
import sys

PROJE_KOKU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJE_KOKU, "diyaliz_veritabani.sqlite")

if PROJE_KOKU not in sys.path:
    sys.path.insert(0, PROJE_KOKU)


def baglan():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
