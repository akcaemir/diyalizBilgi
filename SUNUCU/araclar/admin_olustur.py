# -*- coding: utf-8 -*-
r"""Etkileşimli olarak yeni bir ADMIN hesabı oluşturur (ilk kurulum için).
Kullanım:  .venv\Scripts\python.exe araclar\admin_olustur.py
"""
from datetime import datetime
from getpass import getpass

from _ortak import baglan
from werkzeug.security import generate_password_hash

kullanici_adi = input("Admin kullanıcı adı: ").strip()
ad_soyad = input("Ad Soyad: ").strip() or kullanici_adi
if not kullanici_adi:
    raise SystemExit("Kullanıcı adı boş olamaz.")

sifre = getpass("Şifre (en az 8 karakter): ")
if len(sifre) < 8:
    raise SystemExit("Şifre en az 8 karakter olmalıdır.")
if sifre != getpass("Şifre (tekrar): "):
    raise SystemExit("Şifreler eşleşmiyor.")

with baglan() as conn:
    if conn.execute("SELECT 1 FROM T_KULLANICILAR WHERE LOWER(KULLANICI_ADI) = LOWER(?)", (kullanici_adi,)).fetchone():
        raise SystemExit("Bu kullanıcı adı zaten mevcut.")
    conn.execute(
        "INSERT INTO T_KULLANICILAR (KULLANICI_ADI, SIFRE, AD_SOYAD, ROL, SILME_SIFIRLAMA_YETKISI, KAYIT_TARIHI) "
        "VALUES (?, ?, ?, 'ADMIN', 1, ?)",
        (kullanici_adi, generate_password_hash(sifre), ad_soyad, datetime.now().isoformat()),
    )
print("Admin hesabı oluşturuldu.")
