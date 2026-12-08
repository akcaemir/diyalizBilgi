# -*- coding: utf-8 -*-
r"""Bir kullanıcının şifresini değiştirir.
Kullanım:  .venv\Scripts\python.exe araclar\sifre_degistir.py <kullanici_adi>
"""
import sys
from getpass import getpass

from _ortak import baglan
from werkzeug.security import generate_password_hash

if len(sys.argv) != 2:
    raise SystemExit("Kullanım: sifre_degistir.py <kullanici_adi>")
kullanici_adi = sys.argv[1]

sifre = getpass(f"'{kullanici_adi}' için yeni şifre (en az 8 karakter): ")
if len(sifre) < 8:
    raise SystemExit("Şifre en az 8 karakter olmalıdır.")
if sifre != getpass("Yeni şifre (tekrar): "):
    raise SystemExit("Şifreler eşleşmiyor.")

with baglan() as conn:
    sonuc = conn.execute(
        "UPDATE T_KULLANICILAR SET SIFRE = ? WHERE LOWER(KULLANICI_ADI) = LOWER(?)",
        (generate_password_hash(sifre), kullanici_adi),
    )
    if sonuc.rowcount == 0:
        raise SystemExit("Kullanıcı bulunamadı.")
    # Açık oturumlarını kapat
    conn.execute("DELETE FROM T_OTURUMLAR WHERE LOWER(KULLANICI_ADI) = LOWER(?)", (kullanici_adi,))
print("Şifre güncellendi.")
