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
from datetime import datetime

from flask import Blueprint, jsonify

from oturum import aktif_personel_var_mi
from veritabani import ayarlari_oku, baglan, gece_yarisi_sifirla, maskele

bp = Blueprint("tv", __name__)

GUN_KODLARI = ["PZT", "SAL", "CAR", "PER", "CUM", "CMT", "PAZ"]  # datetime.weekday() sırası
GUN_ADLARI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GUN_GRUPLARI = {
    "PZT_CAR_CUM": ["PZT", "CAR", "CUM"],
    "SAL_PER_CMT": ["SAL", "PER", "CMT"],
    "HER_GUN": GUN_KODLARI[:6],
}


def bugun_gelir_mi(hasta, bugun):
    """Hastanın bugünkü listede olup olmadığı (eski sekreter ekranının kurallarıyla aynı)."""
    tarih = bugun.strftime("%Y-%m-%d")
    gun = GUN_KODLARI[bugun.weekday()]

    if hasta["MANUEL_HARIC_TARIH"] == tarih:          # sadece bugün için çıkarıldı
        return False
    if hasta["BASVURUTURU"] == "ACIL_SERVIS" or hasta["GUN_GRUBU"] == "BUGUN":
        acil_gunu = hasta["ACIL_TARIH"] or (hasta["KAYIT_TARIHI"] or "")[:10]
        return not acil_gunu or acil_gunu == tarih  # acil hasta tek gün gelir
    if hasta["MANUEL_BUGUN_TARIH"] == tarih:          # sadece bugün için eklendi
        return True
    if gun == "PAZ":
        return False
    if hasta["BASVURUTURU"] == "MISAFIR":             # misafir hasta silinene kadar her gün
        return True
    try:
        ozel_gunler = json.loads(hasta["OZEL_GUNLER"] or "null")
    except ValueError:
        ozel_gunler = None
    gunler = ozel_gunler or GUN_GRUPLARI.get(hasta["GUN_GRUBU"], GUN_GRUPLARI["PZT_CAR_CUM"])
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

    with baglan() as conn:
        gece_yarisi_sifirla(conn)
        satirlar = conn.execute("SELECT * FROM VW_DYZ_GUNLUK_HASTA_SEANSLARI").fetchall()

    cevap["ekran"] = "canli"
    cevap["hastalar"] = [
        {
            "isim": maskele(h["HASTAADI"]),
            "durum": h["STATU"] or "BEKLEMEDE",
            "vardiya": h["VARDIYA"],
            "acil": h["BASVURUTURU"] == "ACIL_SERVIS",
        }
        for h in satirlar
        if bugun_gelir_mi(h, simdi)
    ]
    return jsonify(cevap)
