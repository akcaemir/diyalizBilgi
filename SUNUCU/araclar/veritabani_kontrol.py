# -*- coding: utf-8 -*-
"""Ana veritabanındaki tablo/görünümlerin sütunlarını ve kayıt sayılarını gösterir
(eski diyaliz l/veritabani_kontrol.py karşılığı; hasta verisi yazdırılmaz)."""
from _ortak import baglan

with baglan() as conn:
    nesneler = conn.execute(
        "SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') "
        "AND name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ).fetchall()
    for n in nesneler:
        ad = n["name"]
        sutunlar = conn.execute(f'PRAGMA table_info("{ad}")').fetchall()
        adet = conn.execute(f'SELECT COUNT(*) FROM "{ad}"').fetchone()[0]
        print("=" * 60)
        print(f"{ad} ({'tablo' if n['type'] == 'table' else 'görünüm'}) — {adet} kayıt")
        for s in sutunlar:
            print(f"   {s['name']:<24} {s['type']:<10} {'PK' if s['pk'] else ''}")
