# -*- coding: utf-8 -*-
"""
TV ekranının tek veri kaynağı: GET /api/tv

Dönen cevap:
    {
      "ekran": "kapali" | "bekleme" | "canli",
      "calisma_saatleri": "Pazartesi - Cumartesi (07:40 - 18:00)",
      "hastalar": [{"isim": "AHM** YIL***", "durum": "BAGLANDI", "vardiya": "SABAH", "acil": false}, ...]
    }

KVKK: isimler burada maskelenir; açık personel oturumu yoksa liste boş döner.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from flask import Blueprint, jsonify

# Üst dizindeki 'services' paketini erişilebilir yap (C:\Users\BIM\diyalizBilgi)
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from oturum import aktif_personel_var_mi
from services.hasta_seans_service import get_hasta_seanslari
from veritabani import ayarlari_oku, maskele

bp = Blueprint("tv", __name__)

GUN_KODLARI = ["PZT", "SAL", "CAR", "PER", "CUM", "CMT", "PAZ"]  # datetime.weekday() sırası
GUN_ADLARI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GUN_GRUPLARI = {
    "PZT_CAR_CUM": ["PZT", "CAR", "CUM"],
    "SAL_PER_CMT": ["SAL", "PER", "CMT"],
    "HER_GUN": GUN_KODLARI[:6],
}

# API'den gelen vardiyaTanimNo ve statu kodlarının TV arayüzü karşılıkları
VARDIYA_HARITASI = {
    1: "SABAH",
    2: "OGLEN",
    3: "AKSAM",
}

STATU_HARITASI = {
    "B": "BEKLEMEDE",
    "K": "KABUL",
    "A": "BAGLANDI",
    "D": "TABURCU",
}


def bugun_gelir_mi(hasta, bugun):
    """Hastanın bugünkü listede olup olmadığı (eski sekreter ekranının kurallarıyla aynı)."""
    tarih = bugun.strftime("%Y-%m-%d")
    gun = GUN_KODLARI[bugun.weekday()]

    if hasta.get("MANUEL_HARIC_TARIH") == tarih:          # sadece bugün için çıkarıldı
        return False
    if hasta.get("BASVURUTURU") == "ACIL_SERVIS" or hasta.get("GUN_GRUBU") == "BUGUN":
        acil_gunu = hasta.get("ACIL_TARIH") or (hasta.get("KAYIT_TARIHI") or "")[:10]
        return not acil_gunu or acil_gunu == tarih       # acil hasta tek gün gelir
    if hasta.get("MANUEL_BUGUN_TARIH") == tarih:          # sadece bugün için eklendi
        return True
    if gun == "PAZ":
        return False
    if hasta.get("BASVURUTURU") == "MISAFIR":             # misafir hasta silinene kadar her gün
        return True
    try:
        ozel_gunler = json.loads(hasta.get("OZEL_GUNLER") or "null")
    except ValueError:
        ozel_gunler = None
    gunler = ozel_gunler or GUN_GRUPLARI.get(hasta.get("GUN_GRUBU"), GUN_GRUPLARI["PZT_CAR_CUM"])
    return gun in gunler


def mesai_bilgisi(simdi):
    """(mesai içinde mi?, ekranda yazacak çalışma saatleri metni)"""
    a = ayarlari_oku()
    gunler = [g.strip() for g in a["work_days"].split(",") if g.strip()]
    if gunler == GUN_ADLARI[:6]:
        gun_metni = "Pazartesi - Cumartesi"
    else:
        gun_metni = ", ".join(gunler)
    metin = f"{gun_metni} ({a['work_start_time']} - {a['work_end_time']})"

    if a["work_schedule_enabled"] != "1":
        return True, metin
    saat = simdi.strftime("%H:%M")
    acik = GUN_ADLARI[simdi.weekday()] in gunler and a["work_start_time"] <= saat <= a["work_end_time"]
    return acik, metin


def _api_kaydini_tv_formatina_cevir(kayit: dict) -> dict:
    """hasta_seans_service çıktısını TV ekranının beklediği sözlük yapısına dönüştürür."""
    ham_ad = kayit.get("hasta_adi") or ""
    # API zaten '*' ile maskeli döndürüyorsa tekrar bozmamak için kontrol et
    gorunen_ad = ham_ad if "*" in ham_ad else maskele(ham_ad)

    ham_statu = (kayit.get("statu") or "").strip()
    durum = STATU_HARITASI.get(ham_statu, ham_statu or "BEKLEMEDE")

    ham_vardiya = kayit.get("vardiya")
    vardiya = VARDIYA_HARITASI.get(ham_vardiya, str(ham_vardiya or "SABAH"))

    return {
        "isim": gorunen_ad,
        "durum": durum,
        "vardiya": vardiya,
        "acil": (kayit.get("seans_turu") or "").upper() == "A",
    }


@bp.route("/api/tv")
def tv_verisi():
    simdi = datetime.now()
    mesai_ici, calisma_saatleri = mesai_bilgisi(simdi)
    cevap = {"ekran": "kapali", "calisma_saatleri": calisma_saatleri, "hastalar": []}

    if not mesai_ici:
        return jsonify(cevap)
    if not aktif_personel_var_mi():
        cevap["ekran"] = "bekleme"
        return jsonify(cevap)

    bugun_str = simdi.strftime("%Y-%m-%d")
    api_kayitlari = get_hasta_seanslari(bugun_str, bugun_str)

    cevap["ekran"] = "canli"
    cevap["hastalar"] = [
        _api_kaydini_tv_formatina_cevir(k)
        for k in api_kayitlari
    ]
    return jsonify(cevap)