# -*- coding: utf-8 -*-
"""
Kocaeli Üniversitesi Hastanesi Hemodiyaliz Ünitesi - sunucu.

    /yonetim/   personel paneli (giriş, hasta listesi, admin sayfaları)  -> yonetim/
    /api/tv     TV ekranının okuduğu maskeli hasta listesi                -> tv_api.py

Çalıştırma:  .venv\\Scripts\\python.exe app.py   (veya BASLAT.bat)
"""
import socket
import sys
import threading
import webbrowser

from flask import Flask, redirect

import tv_api
import veritabani
from ayarlar import GIZLI_ANAHTAR, PORT
from yonetim import bp as yonetim_bp

app = Flask(__name__, static_folder=None)
app.config["SECRET_KEY"] = GIZLI_ANAHTAR
app.config["JSON_AS_ASCII"] = False
app.register_blueprint(yonetim_bp)
app.register_blueprint(tv_api.bp)


@app.route("/")
def ana_sayfa():
    return redirect("/yonetim/")


@app.after_request
def guvenlik_basliklari(cevap):
    cevap.headers["X-Content-Type-Options"] = "nosniff"
    cevap.headers["X-Frame-Options"] = "SAMEORIGIN"
    return cevap


def yerel_ip_adresleri():
    """Bu bilgisayarın yerel ağ adresleri (TV programına girilecek adres)."""
    adresler = set()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # paket gönderilmez, sadece çıkış arayüzü seçilir
            adresler.add(s.getsockname()[0])
    except OSError:
        pass
    try:
        for bilgi in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            adresler.add(bilgi[4][0])
    except OSError:
        pass
    return sorted(a for a in adresler if not a.startswith("127."))


if __name__ == "__main__":
    veritabani.kur()
    print("=" * 60)
    print("  HEMODİYALİZ ÜNİTESİ SUNUCUSU")
    print(f"  Bu bilgisayardan    : http://localhost:{PORT}/yonetim/")
    for ip in yerel_ip_adresleri():
        print(f"  Ağdaki diğer PC'ler : http://{ip}:{PORT}/yonetim/")
        print(f"  TV programına girilecek adres: {ip}")
    print("  Kapatmak için bu pencereyi kapatın.")
    print("=" * 60)

    if getattr(sys, "frozen", False):  # exe olarak açıldıysa paneli tarayıcıda aç
        threading.Timer(1.5, webbrowser.open, [f"http://localhost:{PORT}/yonetim/"]).start()

    app.run(host="0.0.0.0", port=PORT, debug=False, threaded=True)
