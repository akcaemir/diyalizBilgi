# -*- coding: utf-8 -*-
"""
/yonetim — personelin tek ekranı.

    /yonetim/                 giriş
    /yonetim/hasta-ekrani     hasta listesi, durum/süre güncelleme, hasta ekleme (herkes)
    /yonetim/admin            sekreter hesapları (sadece admin)
    /yonetim/admin/hasta-yonetimi   hasta düzenleme/silme (sadece admin)

Panelin sade değerleri (grup '1'/'2'/'Misafir', durum 'basladi'...) veritabanındaki
alanlara donusum.py ile çevrilir.
"""
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

import oturum
from veritabani import baglan, hasta_sil, hasta_yaz

from . import donusum as d

bp = Blueprint("yonetim", __name__, url_prefix="/yonetim",
               template_folder="templates", static_folder="static")

# Panel tüm hastaları görür (TV görünümü bitenleri 2 dk sonra gizler, burada gizlenmez)
HASTA_SORGUSU = """
    SELECT t.*,
           dhtb.hastadiyalizrefno AS HASTADIYALIZREFNO,
           dhb.hastano AS HASTANO,
           hb.adi AS ADI,
           hb.soyadi AS SOYADI,
           trim(hb.adi || ' ' || hb.soyadi) AS HASTAADI,
           CASE WHEN t.VARDIYA_OZEL = 'BELIRTILMEMIS' THEN 'BELIRTILMEMIS'
                WHEN t.VARDIYATANIMNO = 1 THEN 'SABAH'
                ELSE 'ÖGLEN' END AS VARDIYA
      FROM dyz_hasta_seanslari t
      JOIN dyz_hasta_tedavi_bilgileri dhtb ON t.HASTATEDAVIREFNO = dhtb.hastatedavirefno
      JOIN dyz_hasta_bilgileri dhb ON dhtb.hastadiyalizrefno = dhb.hastadiyalizrefno
      JOIN hasta_bilgileri hb ON dhb.hastano = hb.hastano
"""


def _panel_hasta(satir):
    """Veritabanı satırını şablonların beklediği sade sözlüğe çevirir."""
    return {
        "hasta_no": satir["HASTANO"],
        "ad_soyad": satir["HASTAADI"],
        "grup_no": d.seans_to_grup(satir["GUN_GRUBU"], satir["BASVURUTURU"]),
        "durum": d.statu_to_durum(satir["STATU"]),
        "sure": d.dakika_to_sure(satir["SURE"]),
    }


def _hasta_no_gecerli(deger):
    return deger.isdigit() and len(deger) <= 12 and int(deger) != 0


def hastalari_getir():
    with baglan() as conn:
        satirlar = conn.execute(HASTA_SORGUSU + " ORDER BY CAST(dhb.hastano AS INTEGER)").fetchall()
    return [_panel_hasta(s) for s in satirlar]


def hasta_kaydi(conn, hasta_no):
    return conn.execute(HASTA_SORGUSU + " WHERE dhb.hastano = ?", (str(hasta_no),)).fetchone()


def hasta_guncelle(conn, mevcut, **degisiklikler):
    """Mevcut kaydı değiştirip yazar. Durum değiştiyse bitiş zamanı yeniden hesaplanır."""
    kayit = dict(mevcut)
    kayit.update(degisiklikler)
    if kayit["STATU"] != mevcut["STATU"]:
        kayit["completed_at"] = None
    hasta_yaz(conn, kayit)


def yeni_hasta_ekle(hasta_no, ad_soyad, grup_no):
    """Dosya no zaten varsa False döner."""
    with baglan() as conn:
        if conn.execute("SELECT 1 FROM hasta_bilgileri WHERE hastano = ?", (hasta_no,)).fetchone():
            return False
        hasta_yaz(conn, {
            "HASTASEANSREFNO": int(datetime.now().timestamp() * 1000),
            "HASTANO": hasta_no,
            "HASTAADI": ad_soyad,
            "KAYIT_TARIHI": datetime.now().isoformat(),
            **d.grup_to_seans_alanlari(grup_no),
        })
    return True


# ----------------------------------------------------------------------
# GİRİŞ / YETKİ
# ----------------------------------------------------------------------
def giris_gerekli(f):
    @wraps(f)
    def sarmal(*args, **kwargs):
        kullanici = oturum.oturum_dogrula(session.get("token"))
        if kullanici is None:
            session.clear()
            if request.is_json:
                return jsonify({"basarili": False, "mesaj": "Oturumunuzun süresi doldu. Lütfen tekrar giriş yapın."}), 401
            flash("Devam etmek için giriş yapmalısınız.", "error")
            return redirect(url_for("yonetim.login"))
        session["rol"] = kullanici["ROL"].lower()  # şablonlar 'admin' / 'sekreter' bekler
        return f(*args, **kwargs)
    return sarmal


def admin_gerekli(f):
    @wraps(f)
    def sarmal(*args, **kwargs):
        if session.get("rol") != "admin":
            flash("Bu sayfaya erişim yetkiniz yok.", "error")
            return redirect(url_for("yonetim.hasta_ekrani"))
        return f(*args, **kwargs)
    return sarmal


@bp.route("/", methods=["GET", "POST"])
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if oturum.giris_engelli_mi(ip):
            flash("Çok fazla hatalı giriş denemesi. Lütfen 1 dakika bekleyiniz.", "error")
            return render_template("yonetim/login.html"), 429

        kullanici = oturum.giris_dene(request.form.get("kullanici_adi", "").strip(),
                                      request.form.get("sifre", ""), ip)
        if kullanici:
            session.clear()
            session["token"] = oturum.oturum_ac(kullanici, ip)
            session["kullanici_adi"] = kullanici["KULLANICI_ADI"]
            session["rol"] = str(kullanici["ROL"]).lower()
            flash("Giriş başarılı.", "success")
            return redirect(url_for("yonetim.hasta_ekrani"))
        flash("Kullanıcı adı veya şifre hatalı.", "error")

    return render_template("yonetim/login.html")


@bp.route("/heartbeat", methods=["POST"])
def heartbeat():
    if oturum.oturum_dogrula(session.get("token")) is None:
        return jsonify({"basarili": False}), 401
    return jsonify({"basarili": True})


@bp.route("/logout", methods=["POST"])
def logout():
    if session.get("token"):
        oturum.oturum_kapat(session["token"])
    session.clear()
    flash("Başarıyla çıkış yaptınız.", "success")
    return redirect(url_for("yonetim.login"))

# ------------------------------------------------------------------
# HASTA EKRANI (SEKRETER / HEMŞİRE / ADMİN)
# ------------------------------------------------------------------
@bp.route("/hasta-ekrani")
@giris_gerekli
def hasta_ekrani():
    return render_template(
        "yonetim/hasta_yonetimi.html",
        kullanici_adi=session["kullanici_adi"],
        rol=session["rol"],
        hastalar=hastalari_getir(),
    )


@bp.route("/hasta-ekle", methods=["POST"])
@giris_gerekli
def hasta_ekle():
    veri = request.get_json(silent=True) or {}
    hasta_no = str(veri.get("hasta_no", "")).strip()
    ad_soyad = str(veri.get("ad_soyad", "")).strip()
    grup_no = str(veri.get("grup_no", "")).strip()

    if not hasta_no or not ad_soyad or not grup_no:
        return jsonify({"basarili": False, "mesaj": "Lütfen tüm hasta bilgilerini doldurunuz."}), 400
    if not _hasta_no_gecerli(hasta_no):
        return jsonify({"basarili": False, "mesaj": "Hasta numarası geçerli olmalıdır."}), 400
    if len(ad_soyad) > 50:
        return jsonify({"basarili": False, "mesaj": "Hasta adı ve soyadı en fazla 50 karakter olabilir."}), 400
    if grup_no not in d.GECERLI_GRUPLAR:
        return jsonify({"basarili": False, "mesaj": "Lütfen 1, 2 veya Misafir seçeneklerinden birini seçiniz."}), 400

    try:
        if not yeni_hasta_ekle(hasta_no, ad_soyad, grup_no):
            return jsonify({"basarili": False, "mesaj": "Bu hasta numarası zaten kayıtlı."}), 409
    except sqlite3.Error as hata:
        print("Hasta kayıt hatası:", hata)
        return jsonify({"basarili": False, "mesaj": "Hasta kaydedilirken bir veritabanı hatası oluştu."}), 500

    return jsonify({
        "basarili": True,
        "mesaj": "Hasta başarıyla kaydedildi.",
        "hasta": {"hasta_no": hasta_no, "ad_soyad": ad_soyad, "grup_no": grup_no},
    })


@bp.route("/hasta-durum-guncelle", methods=["POST"])
@giris_gerekli
def hasta_durum_guncelle():
    veri = request.get_json(silent=True) or {}
    hasta_no = str(veri.get("hasta_no", "")).strip()
    durum = str(veri.get("durum", "")).strip()
    sure = str(veri.get("sure", "")).strip()

    if not _hasta_no_gecerli(hasta_no):
        return jsonify({"basarili": False, "mesaj": "Geçersiz hasta numarası."}), 400
    if durum not in d.GECERLI_DURUMLAR or sure not in d.GECERLI_SURELER:
        return jsonify({"basarili": False, "mesaj": "Geçersiz durum veya süre seçimi."}), 400

    try:
        with baglan() as conn:
            mevcut = hasta_kaydi(conn, hasta_no)
            if mevcut is None:
                return jsonify({"basarili": False, "mesaj": "Hasta kaydı bulunamadı."}), 404
            hasta_guncelle(conn, mevcut,
                           STATU=d.durum_to_statu(durum, mevcut["STATU"]),
                           SURE=d.sure_to_dakika(sure, mevcut["SURE"]))
    except sqlite3.Error as hata:
        print("Hasta güncelleme hatası:", hata)
        return jsonify({"basarili": False, "mesaj": "Veritabanı güncelleme hatası."}), 500

    return jsonify({"basarili": True, "mesaj": "Hasta bilgileri güncellendi."})


# ----------------------------------------------------------------------
# ADMİN: SEKRETER HESAPLARI
# ----------------------------------------------------------------------
@bp.route("/admin")
@giris_gerekli
@admin_gerekli
def admin_paneli():
    with baglan() as conn:
        satirlar = conn.execute(
            "SELECT KULLANICI_ID, KULLANICI_ADI, ROL FROM T_KULLANICILAR "
            "WHERE UPPER(ROL) != 'ADMIN' ORDER BY KULLANICI_ADI"
        ).fetchall()
    kullanicilar = [{"id": s["KULLANICI_ID"], "kullanici_adi": s["KULLANICI_ADI"], "rol": s["ROL"]}
                    for s in satirlar]
    return render_template("yonetim/admin_paneli.html", kullanici_adi=session["kullanici_adi"],
                           rol=session["rol"], kullanicilar=kullanicilar, aktif_sayfa="sekreter")


@bp.route("/admin/kullanici-ekle", methods=["POST"])
@giris_gerekli
@admin_gerekli
def kullanici_ekle():
    kullanici_adi = request.form.get("kullanici_adi", "").strip()
    sifre = request.form.get("sifre", "")

    if not kullanici_adi:
        flash("Kullanıcı adı boş olamaz.", "error")
    elif len(kullanici_adi) > 100:
        flash("Kullanıcı adı en fazla 100 karakter olabilir.", "error")
    elif len(sifre) < 8:
        flash("Şifre en az 8 karakter olmalıdır.", "error")
    elif sifre != request.form.get("sifre_tekrar", ""):
        flash("Şifreler eşleşmiyor.", "error")
    else:
        with baglan() as conn:
            if conn.execute("SELECT 1 FROM T_KULLANICILAR WHERE LOWER(KULLANICI_ADI) = LOWER(?)",
                            (kullanici_adi,)).fetchone():
                flash("Bu kullanıcı adı zaten kullanılıyor.", "error")
            else:
                conn.execute(
                    "INSERT INTO T_KULLANICILAR (KULLANICI_ADI, SIFRE, AD_SOYAD, ROL, SILME_SIFIRLAMA_YETKISI, KAYIT_TARIHI) "
                    "VALUES (?, ?, ?, 'SEKRETER', 0, ?)",
                    (kullanici_adi, generate_password_hash(sifre), kullanici_adi, datetime.now().isoformat()),
                )
                flash("Yeni sekreter hesabı oluşturuldu.", "success")

    return redirect(url_for("yonetim.admin_paneli"))


@bp.route("/admin/kullanici-sil/<int:kullanici_id>", methods=["POST"])
@giris_gerekli
@admin_gerekli
def kullanici_sil(kullanici_id):
    with baglan() as conn:
        kullanici = conn.execute("SELECT KULLANICI_ADI, ROL FROM T_KULLANICILAR WHERE KULLANICI_ID = ?",
                                 (kullanici_id,)).fetchone()
        if kullanici is None:
            flash("Kullanıcı bulunamadı.", "error")
        elif str(kullanici["ROL"]).upper() == "ADMIN":
            flash("Admin hesabı bu ekrandan silinemez.", "error")
        else:
            conn.execute("DELETE FROM T_OTURUMLAR WHERE KULLANICI_ID = ?", (kullanici_id,))
            conn.execute("DELETE FROM T_KULLANICILAR WHERE KULLANICI_ID = ?", (kullanici_id,))
            flash(f'{kullanici["KULLANICI_ADI"]} hesabı silindi.', "success")
    return redirect(url_for("yonetim.admin_paneli"))


# ----------------------------------------------------------------------
# ADMİN: HASTA YÖNETİMİ
# ----------------------------------------------------------------------
@bp.route("/admin/hasta-yonetimi")
@giris_gerekli
@admin_gerekli
def admin_hasta_yonetimi():
    return render_template("yonetim/admin_hasta_yonetimi.html", kullanici_adi=session["kullanici_adi"],
                           rol=session["rol"], hastalar=hastalari_getir(), aktif_sayfa="hasta")


@bp.route("/admin/hasta-ekle", methods=["POST"])
@giris_gerekli
@admin_gerekli
def admin_hasta_ekle():
    hasta_no = request.form.get("hasta_no", "").strip()
    ad_soyad = request.form.get("ad_soyad", "").strip()
    grup_no = request.form.get("grup_no", "").strip()

    if not hasta_no or not ad_soyad or not grup_no:
        flash("Lütfen bütün hasta bilgilerini doldurunuz.", "error")
    elif not _hasta_no_gecerli(hasta_no):
        flash("Hasta numarası 1-12 basamaklı, sıfırdan farklı bir sayı olmalıdır.", "error")
    elif len(ad_soyad) > 50:
        flash("Hasta adı ve soyadı en fazla 50 karakter olabilir.", "error")
    elif grup_no not in d.GECERLI_GRUPLAR:
        flash("Geçersiz grup numarası.", "error")
    elif yeni_hasta_ekle(hasta_no, ad_soyad, grup_no):
        flash("Hasta başarıyla eklendi.", "success")
    else:
        flash("Bu hasta numarası zaten kayıtlı.", "error")

    return redirect(url_for("yonetim.admin_hasta_yonetimi"))


@bp.route("/admin/hasta-guncelle/<eski_hasta_no>", methods=["POST"])
@giris_gerekli
@admin_gerekli
def admin_hasta_guncelle(eski_hasta_no):
    yeni_hasta_no = request.form.get("hasta_no", "").strip()
    ad_soyad = request.form.get("ad_soyad", "").strip()
    grup_no = request.form.get("grup_no", "").strip()
    durum = request.form.get("durum", "").strip()
    sure = request.form.get("sure", "").strip()
    hedef = url_for("yonetim.admin_hasta_yonetimi")

    if not _hasta_no_gecerli(yeni_hasta_no) or not _hasta_no_gecerli(eski_hasta_no):
        flash("Hasta numarası 1-12 basamaklı, sıfırdan farklı bir sayı olmalıdır.", "error")
        return redirect(hedef)
    if not ad_soyad or len(ad_soyad) > 50:
        flash("Hasta adı ve soyadı boş olamaz ve en fazla 50 karakter olabilir.", "error")
        return redirect(hedef)
    if grup_no not in d.GECERLI_GRUPLAR or durum not in d.GECERLI_DURUMLAR or sure not in d.GECERLI_SURELER:
        flash("Geçersiz grup, durum veya süre seçimi.", "error")
        return redirect(hedef)

    with baglan() as conn:
        mevcut = hasta_kaydi(conn, eski_hasta_no)
        if mevcut is None:
            flash("Hasta kaydı bulunamadı.", "error")
            return redirect(hedef)
        if yeni_hasta_no != eski_hasta_no:
            if conn.execute("SELECT 1 FROM hasta_bilgileri WHERE hastano = ?", (yeni_hasta_no,)).fetchone():
                flash("Bu hasta numarası başka bir hastaya ait.", "error")
                return redirect(hedef)
            conn.execute("DELETE FROM hasta_bilgileri WHERE hastano = ?", (eski_hasta_no,))
        hasta_guncelle(conn, mevcut,
                       HASTANO=yeni_hasta_no,
                       HASTAADI=ad_soyad,
                       STATU=d.durum_to_statu(durum, mevcut["STATU"]),
                       SURE=d.sure_to_dakika(sure, mevcut["SURE"]),
                       **d.grup_to_seans_alanlari(grup_no, dict(mevcut)))
    flash("Hasta bilgileri başarıyla güncellendi.", "success")
    return redirect(hedef)


@bp.route("/admin/hasta-sil/<int:hasta_no>", methods=["POST"])
@giris_gerekli
@admin_gerekli
def admin_hasta_sil(hasta_no):
    with baglan() as conn:
        mevcut = hasta_kaydi(conn, hasta_no)
    if mevcut is None:
        flash("Silinecek hasta bulunamadı.", "error")
    else:
        hasta_sil(mevcut)  # önce silinen_hastalar.sqlite arşivine kopyalanır
        flash("Hasta başarıyla silindi.", "success")
    return redirect(url_for("yonetim.admin_hasta_yonetimi"))
