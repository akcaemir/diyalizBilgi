# -*- coding: utf-8 -*-
"""
SQLite veritabanı: bağlantı, tablo kurulumu, hasta yazma ve silme.

Hasta bilgisi HBYS (Oracle) yapısına uygun 4 tabloya bölünmüştür:
    hasta_bilgileri (hastano, adi, soyadi)
      └─ dyz_hasta_bilgileri (hastadiyalizrefno)
           └─ dyz_hasta_tedavi_bilgileri (hastatedavirefno)
                └─ dyz_hasta_seanslari (HASTASEANSREFNO, STATU, SURE, GUN_GRUBU ...)
VW_DYZ_GUNLUK_HASTA_SEANSLARI görünümü bunları birleştirir ve seansı biten
hastaları 2 dakika sonra listeden çıkarır (TV bunu kullanır).
"""
import json
import sqlite3
from datetime import datetime, timezone

from werkzeug.security import check_password_hash

from ayarlar import ANA_DB, ARSIV_DB

BITMIS_DURUMLAR = ("TAMAMLANDI", "TABURCU", "COMPLETED", "AYRILDI", "YARIDA_KALDI")


def baglan(yol=ANA_DB):
    conn = sqlite3.connect(yol)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")  # TV okurken panel yazabilsin
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


TABLOLAR = """
CREATE TABLE IF NOT EXISTS T_KULLANICILAR (
    KULLANICI_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    KULLANICI_ADI TEXT UNIQUE NOT NULL,
    SIFRE TEXT NOT NULL,                       -- werkzeug hash
    AD_SOYAD TEXT NOT NULL,
    ROL TEXT NOT NULL,                         -- ADMIN / SEKRETER / HEMSIRE
    SILME_SIFIRLAMA_YETKISI INTEGER DEFAULT 0,
    KAYIT_TARIHI TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS T_OTURUMLAR (
    TOKEN TEXT PRIMARY KEY,
    KULLANICI_ID INTEGER NOT NULL,
    KULLANICI_ADI TEXT NOT NULL,
    ROL TEXT NOT NULL,
    IP_ADRESI TEXT,
    SON_ISLEM_TARIHI TEXT NOT NULL,
    BITIS_TARIHI TEXT NOT NULL                 -- her istekte 60 sn ileri alınır
);
CREATE TABLE IF NOT EXISTS T_SISTEM_AYARLARI (
    AYAR_ANAHTAR TEXT PRIMARY KEY,
    AYAR_DEGER TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hasta_bilgileri (
    hastano TEXT PRIMARY KEY,
    adi TEXT NOT NULL,
    soyadi TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dyz_hasta_bilgileri (
    hastadiyalizrefno INTEGER PRIMARY KEY,
    hastano TEXT NOT NULL REFERENCES hasta_bilgileri(hastano)
);
CREATE TABLE IF NOT EXISTS dyz_hasta_tedavi_bilgileri (
    hastatedavirefno INTEGER PRIMARY KEY,
    hastadiyalizrefno INTEGER NOT NULL REFERENCES dyz_hasta_bilgileri(hastadiyalizrefno)
);
CREATE TABLE IF NOT EXISTS dyz_hasta_seanslari (
    HASTASEANSREFNO INTEGER PRIMARY KEY,
    HASTATEDAVIREFNO INTEGER NOT NULL REFERENCES dyz_hasta_tedavi_bilgileri(hastatedavirefno),
    KABULTARIHI TEXT,
    HASTABASVURUREFNO INTEGER,
    HASTAHIZMETREFNO INTEGER,
    SEANSTARIHI TEXT,
    VARDIYATANIMNO INTEGER DEFAULT 1,          -- 1 sabah, 2 öğlen
    VARDIYA_OZEL TEXT,                         -- 'BELIRTILMEMIS'
    SEANSTURU TEXT DEFAULT 'HEMODIYALIZ',
    SURE INTEGER DEFAULT 180,                  -- dakika
    BASVURUTURU TEXT DEFAULT 'PLANLANDI',      -- PLANLANDI / MISAFIR / ACIL_SERVIS
    KABULIPTALNEDENNO INTEGER,
    KABULIPTALTARIHI TEXT,
    kabuliptalaciklama TEXT DEFAULT '',
    IPTALEDENP TEXT,
    IPTALTARIHI TEXT,
    STATU TEXT DEFAULT 'BEKLEMEDE',
    completed_at TEXT,                         -- seans bitiş anı (2 dk kuralı)
    GUN_GRUBU TEXT DEFAULT 'PZT_CAR_CUM',      -- PZT_CAR_CUM / SAL_PER_CMT / HER_GUN / BUGUN
    OZEL_GUNLER TEXT,                          -- JSON gün listesi, örn ["PZT","PER"]
    SEANS_SAATI TEXT DEFAULT '',
    GUNLUK_SAATLER TEXT,
    KAYIT_TARIHI TEXT,
    ACIL_TARIH TEXT,
    MANUEL_BUGUN_TARIH TEXT,
    MANUEL_HARIC_TARIH TEXT,
    HEMODIYALIZ_GECMISI INTEGER DEFAULT 50
);

DROP VIEW IF EXISTS VW_DYZ_GUNLUK_HASTA_SEANSLARI;
CREATE VIEW VW_DYZ_GUNLUK_HASTA_SEANSLARI AS
SELECT trim(hb.adi || ' ' || hb.soyadi) AS HASTAADI,
       dhb.hastano AS HASTANO,
       dhtb.hastadiyalizrefno AS HASTADIYALIZREFNO,
       CASE WHEN t.VARDIYA_OZEL = 'BELIRTILMEMIS' THEN 'BELIRTILMEMIS'
            WHEN t.VARDIYATANIMNO = 1 THEN 'SABAH'
            ELSE 'ÖGLEN' END AS VARDIYA,
       t.*
  FROM dyz_hasta_seanslari t
  LEFT JOIN dyz_hasta_tedavi_bilgileri dhtb ON t.HASTATEDAVIREFNO = dhtb.hastatedavirefno
  LEFT JOIN dyz_hasta_bilgileri dhb ON dhtb.hastadiyalizrefno = dhb.hastadiyalizrefno
  LEFT JOIN hasta_bilgileri hb ON dhb.hastano = hb.hastano
 WHERE t.STATU NOT IN ('TAMAMLANDI', 'TABURCU', 'COMPLETED', 'AYRILDI', 'YARIDA_KALDI')
    OR t.completed_at IS NULL
    OR datetime(t.completed_at, '+2 minutes') >= datetime('now');
"""

ARSIV_TABLOSU = """
CREATE TABLE IF NOT EXISTS T_SILINEN_HASTALAR (
    SILINME_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    SILINME_TARIHI TEXT NOT NULL,
    SILINME_NEDENI TEXT,
    HASTASEANSREFNO INTEGER,
    HASTANO TEXT,
    HASTAADI TEXT,
    ADI TEXT,
    SOYADI TEXT,
    TCKIMLIKNO TEXT,
    HEMODIYALIZ_GECMISI INTEGER,
    VARDIYA TEXT,
    YATAKNO INTEGER,
    GUN_GRUBU TEXT,
    OZEL_GUNLER TEXT,
    SURE INTEGER,
    STATU TEXT,
    BASVURUTURU TEXT,
    MERKEZ TEXT,
    KAYIT_TARIHI TEXT,
    ACIL_TARIH TEXT,
    DETAY_JSON TEXT
);
"""

VARSAYILAN_AYARLAR = {
    "work_start_time": "07:40",
    "work_end_time": "18:00",
    "work_days": "Pazartesi,Salı,Çarşamba,Perşembe,Cuma,Cumartesi",
    "work_schedule_enabled": "1",
}


def kur():
    """Sunucu açılırken bir kez çalışır: eksik tabloları ve varsayılan ayarları oluşturur."""
    with baglan() as conn:
        conn.executescript(TABLOLAR)
        for anahtar, deger in VARSAYILAN_AYARLAR.items():
            conn.execute("INSERT OR IGNORE INTO T_SISTEM_AYARLARI VALUES (?, ?)", (anahtar, deger))
        kullanicilar = conn.execute("SELECT KULLANICI_ADI, SIFRE FROM T_KULLANICILAR").fetchall()
    with baglan(ARSIV_DB) as arsiv:
        arsiv.executescript(ARSIV_TABLOSU)

    if not kullanicilar:
        print("[UYARI] Hiç kullanıcı yok. İlk admin için: araclar\\admin_olustur.py")
    for k in kullanicilar:
        if any(check_password_hash(k["SIFRE"], s) for s in ("123", "1234", "123456")):
            print(f"[UYARI] '{k['KULLANICI_ADI']}' hesabının şifresi çok basit. "
                  f"Değiştirmek için: araclar\\sifre_degistir.py {k['KULLANICI_ADI']}")


def ayarlari_oku():
    with baglan() as conn:
        satirlar = conn.execute("SELECT AYAR_ANAHTAR, AYAR_DEGER FROM T_SISTEM_AYARLARI").fetchall()
    ayarlar = dict(VARSAYILAN_AYARLAR)
    ayarlar.update({s["AYAR_ANAHTAR"]: s["AYAR_DEGER"] for s in satirlar})
    return ayarlar


def gece_yarisi_sifirla(conn):
    """Yeni güne geçildiyse bütün seans durumlarını 'BEKLEMEDE'ye çeker (günde bir kez)."""
    bugun = datetime.now().strftime("%Y-%m-%d")
    satir = conn.execute(
        "SELECT AYAR_DEGER FROM T_SISTEM_AYARLARI WHERE AYAR_ANAHTAR = 'SON_CALISMA_TARIHI'"
    ).fetchone()
    if satir and satir["AYAR_DEGER"] == bugun:
        return
    conn.execute("UPDATE dyz_hasta_seanslari SET STATU = 'BEKLEMEDE', completed_at = NULL")
    conn.execute("INSERT OR REPLACE INTO T_SISTEM_AYARLARI VALUES ('SON_CALISMA_TARIHI', ?)", (bugun,))
    conn.commit()


def maskele(ad_soyad):
    """KVKK: her kelimenin ilk 3 harfi açık kalır. 'AHMET YILMAZ' -> 'AHM** YIL***'"""
    parcalar = str(ad_soyad or "").split()
    if not parcalar:
        return "***"
    return " ".join(p + "***" if len(p) <= 3 else p[:3] + "*" * (len(p) - 3) for p in parcalar)


def _ad_soyad_ayir(ad_soyad):
    """Son kelime soyadıdır: 'MEHMET ALİ YILMAZ' -> ('MEHMET ALİ', 'YILMAZ')"""
    parcalar = str(ad_soyad or "").split() or ["İsimsiz"]
    return " ".join(parcalar[:-1]) or parcalar[0], parcalar[-1] if len(parcalar) > 1 else ""


def hasta_yaz(conn, r):
    """Bir hasta kaydını 4 tabloya yazar (varsa günceller). commit çağıranın işidir."""
    simdi = datetime.now().isoformat()
    seans_ref = int(r["HASTASEANSREFNO"])
    tedavi_ref = int(r.get("HASTATEDAVIREFNO") or seans_ref + 40000)
    diyaliz_ref = int(r.get("HASTADIYALIZREFNO") or seans_ref + 10000)
    hasta_no = str(r.get("HASTANO") or seans_ref).strip()
    adi, soyadi = _ad_soyad_ayir(r.get("HASTAADI"))

    statu = r.get("STATU") or "BEKLEMEDE"
    utc_simdi = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    bitis = (r.get("completed_at") or utc_simdi) if statu in BITMIS_DURUMLAR else None
    vardiya = str(r.get("VARDIYA") or "SABAH").upper()
    ozel_gunler = r.get("OZEL_GUNLER")
    if isinstance(ozel_gunler, list):
        ozel_gunler = json.dumps(ozel_gunler, ensure_ascii=False)

    conn.execute("INSERT OR REPLACE INTO hasta_bilgileri VALUES (?, ?, ?)", (hasta_no, adi, soyadi))
    conn.execute("INSERT OR REPLACE INTO dyz_hasta_bilgileri VALUES (?, ?)", (diyaliz_ref, hasta_no))
    conn.execute("INSERT OR REPLACE INTO dyz_hasta_tedavi_bilgileri VALUES (?, ?)", (tedavi_ref, diyaliz_ref))
    conn.execute(
        """INSERT OR REPLACE INTO dyz_hasta_seanslari (
               HASTASEANSREFNO, HASTATEDAVIREFNO, KABULTARIHI, HASTABASVURUREFNO, HASTAHIZMETREFNO,
               SEANSTARIHI, VARDIYATANIMNO, VARDIYA_OZEL, SEANSTURU, SURE, BASVURUTURU,
               kabuliptalaciklama, STATU, completed_at, GUN_GRUBU, OZEL_GUNLER, SEANS_SAATI,
               GUNLUK_SAATLER, KAYIT_TARIHI, ACIL_TARIH, MANUEL_BUGUN_TARIH, MANUEL_HARIC_TARIH,
               HEMODIYALIZ_GECMISI)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            seans_ref, tedavi_ref,
            r.get("KABULTARIHI") or simdi,
            r.get("HASTABASVURUREFNO") or seans_ref + 20000,
            r.get("HASTAHIZMETREFNO") or seans_ref + 30000,
            r.get("SEANSTARIHI") or simdi,
            1 if vardiya == "SABAH" else 2,
            "BELIRTILMEMIS" if vardiya == "BELIRTILMEMIS" else None,
            r.get("SEANSTURU") or "HEMODIYALIZ",
            int(r.get("SURE") or 180),
            r.get("BASVURUTURU") or "PLANLANDI",
            r.get("kabuliptalaciklama") or "",
            statu, bitis,
            r.get("GUN_GRUBU") or "PZT_CAR_CUM",
            ozel_gunler,
            r.get("SEANS_SAATI") or "",
            r.get("GUNLUK_SAATLER"),
            str(r["KAYIT_TARIHI"])[:10] if r.get("KAYIT_TARIHI") else None,
            r.get("ACIL_TARIH"),
            r.get("MANUEL_BUGUN_TARIH"),
            r.get("MANUEL_HARIC_TARIH"),
            int(r.get("HEMODIYALIZ_GECMISI") or 50),
        ),
    )


def hasta_sil(kayit):
    """Hastayı önce silinen_hastalar.sqlite arşivine kopyalar, sonra 4 tablodan siler."""
    k = dict(kayit)
    with baglan(ARSIV_DB) as arsiv:
        arsiv.execute(
            """INSERT INTO T_SILINEN_HASTALAR (
                   SILINME_TARIHI, SILINME_NEDENI, HASTASEANSREFNO, HASTANO, HASTAADI, ADI, SOYADI,
                   VARDIYA, GUN_GRUBU, OZEL_GUNLER, SURE, STATU, BASVURUTURU, KAYIT_TARIHI, DETAY_JSON)
               VALUES (?, 'Yönetim paneli', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now().isoformat(), k["HASTASEANSREFNO"], k["HASTANO"], k["HASTAADI"],
             k.get("ADI"), k.get("SOYADI"), k.get("VARDIYA"), k.get("GUN_GRUBU"), k.get("OZEL_GUNLER"),
             k.get("SURE"), k.get("STATU"), k.get("BASVURUTURU"), k.get("KAYIT_TARIHI"),
             json.dumps(k, ensure_ascii=False)),
        )
    with baglan() as conn:  # çocuk tablodan ebeveyne doğru sil
        conn.execute("DELETE FROM dyz_hasta_seanslari WHERE HASTASEANSREFNO = ?", (k["HASTASEANSREFNO"],))
        conn.execute("DELETE FROM dyz_hasta_tedavi_bilgileri WHERE hastatedavirefno = ?", (k["HASTATEDAVIREFNO"],))
        conn.execute("DELETE FROM dyz_hasta_bilgileri WHERE hastadiyalizrefno = ?", (k["HASTADIYALIZREFNO"],))
        conn.execute("DELETE FROM hasta_bilgileri WHERE hastano = ?", (k["HASTANO"],))
