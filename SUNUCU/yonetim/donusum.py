# -*- coding: utf-8 -*-
"""
/yonetim paneli (eski DiyalizTakip) ile ana sistemin (Oracle HBYS şeması) arasındaki
değer dönüşümleri.

Yönetim paneli ekranları kendi sade sözlüğünü kullanır:
    grup  : '1', '2', 'Misafir'
    durum : '', 'hazirlaniyor', 'basladi', 'bitti', 'transfer', 'iptal'
    sure  : '', '30dk', '1saat' ... '6saat'

Ana sistem ise dyz_hasta_seanslari tablosunda şunları saklar:
    VARDIYATANIMNO (1/2), VARDIYA_OZEL ('BELIRTILMEMIS'), BASVURUTURU ('MISAFIR' ...)
    STATU (BEKLEMEDE, KATETER_TAKILIYOR, BAGLANDI, TAMAMLANDI, AYRILDI, YARIDA_KALDI ...)
    SURE (dakika)
"""

GECERLI_GRUPLAR = ["1", "2", "Misafir"]
GECERLI_DURUMLAR = ["", "hazirlaniyor", "basladi", "bitti", "transfer", "iptal"]
GECERLI_SURELER = ["", "30dk", "1saat", "2saat", "3saat", "4saat", "5saat", "6saat"]

# Yönetim paneli durumu -> ana sistem STATU
DURUM_TO_STATU = {
    "": "BEKLEMEDE",
    "hazirlaniyor": "KATETER_TAKILIYOR",
    "basladi": "BAGLANDI",
    "bitti": "TAMAMLANDI",
    "transfer": "AYRILDI",       # Yaklaşık eşleme: üniteden ayrıldı
    "iptal": "YARIDA_KALDI",     # Yaklaşık eşleme: seans durduruldu
}

# Ana sistem STATU -> yönetim paneli durumu (ekranda gösterim için)
STATU_TO_DURUM = {
    "BEKLEMEDE": "",
    "YAKINI_CAGRILIYOR": "",
    "ODAYA_CAGRILDI": "hazirlaniyor",
    "KATETER_TAKILIYOR": "hazirlaniyor",
    "BAGLANDI": "basladi",
    "TEDAVI_SURUYOR": "basladi",
    "TAMAMLANDI": "bitti",
    "TABURCU": "bitti",
    "COMPLETED": "bitti",
    "AYRILDI": "transfer",
    "YARIDA_KALDI": "iptal",
}

MISAFIR_BASVURU = "MISAFIR"


def statu_to_durum(statu):
    return STATU_TO_DURUM.get(str(statu or "").upper(), "")


def durum_to_statu(durum, mevcut_statu=None):
    """Paneldeki durum, mevcut STATU'nun panel karşılığıyla aynıysa ana sistemdeki
    daha ayrıntılı durumu (ör. YAKINI_CAGRILIYOR, ODAYA_CAGRILDI) ezmeden korur."""
    if mevcut_statu is not None and statu_to_durum(mevcut_statu) == durum:
        return mevcut_statu
    return DURUM_TO_STATU[durum]


def dakika_to_sure(dakika):
    try:
        dk = int(dakika)
    except (TypeError, ValueError):
        return ""
    if dk == 30:
        return "30dk"
    if dk % 60 == 0 and 1 <= dk // 60 <= 6:
        return f"{dk // 60}saat"
    return ""


def sure_to_dakika(sure, mevcut_dakika=None):
    """'' = değiştirme (ana sistemde süre zorunlu olduğundan mevcut değer / 180 dk korunur)."""
    if not sure:
        return int(mevcut_dakika or 180)
    if sure == "30dk":
        return 30
    return int(sure.replace("saat", "")) * 60


# Paneldeki grup = haftalık gün grubu (1: Pzt-Çar-Cum, 2: Sal-Per-Cmt), vardiya değil.
GRUP_TO_GUN = {"1": "PZT_CAR_CUM", "2": "SAL_PER_CMT"}


def seans_to_grup(gun_grubu, basvuru_turu):
    if str(basvuru_turu or "").upper() == MISAFIR_BASVURU:
        return "Misafir"
    return "2" if str(gun_grubu or "").upper() == "SAL_PER_CMT" else "1"


def grup_to_seans_alanlari(grup, mevcut=None):
    """Grup değerini GUN_GRUBU/BASVURUTURU alanlarına çevirir.
    Grup değişmediyse mevcut değerler (ör. HER_GUN, ACIL_SERVIS) korunur."""
    mevcut = mevcut or {}
    if mevcut and seans_to_grup(mevcut.get("GUN_GRUBU"), mevcut.get("BASVURUTURU")) == grup:
        return {}
    if grup == "Misafir":
        return {"BASVURUTURU": MISAFIR_BASVURU}
    basvuru = mevcut.get("BASVURUTURU")
    if not basvuru or str(basvuru).upper() == MISAFIR_BASVURU:
        basvuru = "PLANLANDI"
    return {"GUN_GRUBU": GRUP_TO_GUN[grup], "BASVURUTURU": basvuru}
