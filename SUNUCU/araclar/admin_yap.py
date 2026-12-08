# -*- coding: utf-8 -*-
r"""Bir kullanıcıyı ADMIN rolüne yükseltir (eski diyaliz l/admin_yap.py karşılığı).
Kullanım:  .venv\Scripts\python.exe araclar\admin_yap.py <kullanici_adi>
"""
import sys

from _ortak import baglan

if len(sys.argv) != 2:
    raise SystemExit("Kullanım: admin_yap.py <kullanici_adi>")
kullanici_adi = sys.argv[1]

with baglan() as conn:
    sonuc = conn.execute(
        "UPDATE T_KULLANICILAR SET ROL = 'ADMIN', SILME_SIFIRLAMA_YETKISI = 1 WHERE LOWER(KULLANICI_ADI) = LOWER(?)",
        (kullanici_adi,),
    )
print(f"{kullanici_adi} kullanıcısı admin yapıldı." if sonuc.rowcount else "Kullanıcı bulunamadı.")
