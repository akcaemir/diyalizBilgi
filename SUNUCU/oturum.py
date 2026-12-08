# -*- coding: utf-8 -*-
"""
Personel oturumları (T_OTURUMLAR tablosu).

Panel açık olduğu sürece her 15 sn'de bir /yonetim/heartbeat çağrılır ve oturum
60 sn uzatılır. Tarayıcı kapanınca oturum düşer; hiç oturum kalmazsa TV hasta
listesini gizler (KVKK).
"""
import secrets
import time
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash

from ayarlar import OTURUM_SURESI_SN
from veritabani import baglan

# --- Kaba kuvvet koruması: aynı IP'den 60 sn içinde en fazla 5 hatalı giriş ---
_hatali_girisler = {}


def giris_engelli_mi(ip):
    simdi = time.time()
    _hatali_girisler[ip] = [t for t in _hatali_girisler.get(ip, []) if simdi - t < 60]
    return len(_hatali_girisler[ip]) >= 5


def giris_dene(kullanici_adi, sifre, ip):
    """Şifre doğruysa kullanıcı satırını, değilse None döner."""
    with baglan() as conn:
        kullanici = conn.execute(
            "SELECT * FROM T_KULLANICILAR WHERE LOWER(KULLANICI_ADI) = LOWER(?)", (kullanici_adi,)
        ).fetchone()
    if kullanici and check_password_hash(kullanici["SIFRE"], sifre):
        _hatali_girisler.pop(ip, None)
        return kullanici
    _hatali_girisler.setdefault(ip, []).append(time.time())
    return None


def _bitis_zamani():
    return (datetime.now() + timedelta(seconds=OTURUM_SURESI_SN)).isoformat()


def oturum_ac(kullanici, ip):
    token = secrets.token_hex(32)
    with baglan() as conn:
        conn.execute(
            "INSERT INTO T_OTURUMLAR VALUES (?, ?, ?, ?, ?, ?, ?)",
            (token, kullanici["KULLANICI_ID"], kullanici["KULLANICI_ADI"], str(kullanici["ROL"]).upper(),
             ip, datetime.now().isoformat(), _bitis_zamani()),
        )
    return token


def oturum_dogrula(token):
    """Oturum geçerliyse süresini uzatır ve {KULLANICI_ID, KULLANICI_ADI, ROL} döner."""
    if not token:
        return None
    simdi = datetime.now().isoformat()
    with baglan() as conn:
        oturum = conn.execute(
            "SELECT KULLANICI_ID, KULLANICI_ADI, ROL FROM T_OTURUMLAR WHERE TOKEN = ? AND BITIS_TARIHI > ?",
            (token, simdi),
        ).fetchone()
        if oturum:
            conn.execute(
                "UPDATE T_OTURUMLAR SET SON_ISLEM_TARIHI = ?, BITIS_TARIHI = ? WHERE TOKEN = ?",
                (simdi, _bitis_zamani(), token),
            )
    return dict(oturum) if oturum else None


def oturum_kapat(token):
    with baglan() as conn:
        conn.execute("DELETE FROM T_OTURUMLAR WHERE TOKEN = ?", (token,))


def aktif_personel_var_mi():
    """Süresi dolan oturumları temizler; açık oturum kaldıysa True."""
    simdi = datetime.now().isoformat()
    with baglan() as conn:
        conn.execute("DELETE FROM T_OTURUMLAR WHERE BITIS_TARIHI <= ?", (simdi,))
        return conn.execute("SELECT 1 FROM T_OTURUMLAR LIMIT 1").fetchone() is not None
