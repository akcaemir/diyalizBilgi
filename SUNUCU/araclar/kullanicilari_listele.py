# -*- coding: utf-8 -*-
"""Tüm kullanıcı hesaplarını listeler (eski diyaliz l/kontrol.py karşılığı)."""
from _ortak import baglan

with baglan() as conn:
    kullanicilar = conn.execute(
        "SELECT KULLANICI_ID, KULLANICI_ADI, AD_SOYAD, ROL, COALESCE(SILME_SIFIRLAMA_YETKISI, 0) AS YETKI "
        "FROM T_KULLANICILAR ORDER BY KULLANICI_ID"
    ).fetchall()

for k in kullanicilar:
    print(f"ID: {k['KULLANICI_ID']} | Kullanıcı adı: {k['KULLANICI_ADI']} | Ad Soyad: {k['AD_SOYAD']} "
          f"| Rol: {k['ROL']} | Silme/Sıfırlama: {'Evet' if k['YETKI'] else 'Hayır'}")
if not kullanicilar:
    print("Veritabanında hiç kullanıcı yok. araclar\\admin_olustur.py ile oluşturun.")
