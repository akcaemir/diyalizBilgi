# -*- coding: utf-8 -*-
"""Dosya yolları, .env ve port. Diğer modüller ayarları buradan alır."""
import os
import secrets
import sys

# Veri dosyaları: geliştirmede bu klasörde, exe'de exe'nin yanında
if getattr(sys, "frozen", False):
    VERI_KLASORU = os.path.dirname(sys.executable)
else:
    VERI_KLASORU = os.path.dirname(os.path.abspath(__file__))

ANA_DB = os.path.join(VERI_KLASORU, "diyaliz_veritabani.sqlite")
ARSIV_DB = os.path.join(VERI_KLASORU, "silinen_hastalar.sqlite")  # silinen hastaların kopyası
ENV_DOSYASI = os.path.join(VERI_KLASORU, ".env")

OTURUM_SURESI_SN = 60  # panel kapanırsa oturum 60 sn sonra düşer, TV bekleme moduna geçer


def _env_yukle():
    """.env satırlarını (ANAHTAR=DEGER) ortama yükler. Gizli anahtar yoksa üretip kaydeder."""
    if os.path.exists(ENV_DOSYASI):
        with open(ENV_DOSYASI, encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if satir and not satir.startswith("#") and "=" in satir:
                    anahtar, deger = satir.split("=", 1)
                    os.environ.setdefault(anahtar.strip(), deger.strip().strip("\"'"))
    if not os.environ.get("FLASK_SECRET_KEY"):
        anahtar = secrets.token_hex(32)
        with open(ENV_DOSYASI, "a", encoding="utf-8") as f:
            f.write(f"FLASK_SECRET_KEY={anahtar}\n")
        os.environ["FLASK_SECRET_KEY"] = anahtar


_env_yukle()
os.environ.setdefault("FLASK_SKIP_DOTENV", "1")  # .env'i biz okuyoruz; Flask'ın uyarısını sustur
GIZLI_ANAHTAR = os.environ["FLASK_SECRET_KEY"]
PORT = int(os.environ.get("PORT", 5000))

# Windows konsolu emoji/Türkçe basamazsa program çökmesin
for _akis in (sys.stdout, sys.stderr):
    if _akis and hasattr(_akis, "reconfigure"):
        _akis.reconfigure(errors="replace")
