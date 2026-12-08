# -*- coding: utf-8 -*-
"""
DiyalizTV: bekleme salonundaki TV bilgisayarında çalışan program.

- web/ klasöründeki sayfayı http://127.0.0.1:5055 adresinde sunar.
- Sayfanın /api/... istekleri ana sunucuya aktarılır (adres tv_sunucu.txt içinde).
- Edge'i tam ekran (kiosk) açar.

Sadece Python standart kütüphanesi kullanılır.
"""
import os
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

YEREL_PORT = 5055
DONMUS = getattr(sys, "frozen", False)  # exe olarak mı çalışıyor?
WEB_KLASORU = os.path.join(sys._MEIPASS if DONMUS else os.path.dirname(os.path.abspath(__file__)), "web")
PROGRAM_KLASORU = os.path.dirname(sys.executable if DONMUS else os.path.abspath(__file__))
AYAR_DOSYASI = os.path.join(PROGRAM_KLASORU, "tv_sunucu.txt")


def sunucu_adresi():
    """tv_sunucu.txt'den okur; yoksa kullanıcıya sorup kaydeder. '192.168.1.20' -> 'http://192.168.1.20:5000'"""
    adres = ""
    if os.path.exists(AYAR_DOSYASI):
        with open(AYAR_DOSYASI, encoding="utf-8") as f:
            adres = f.read().strip()
    if not adres:
        print("Sunucu bilgisayarın IP adresini girin (sunucu penceresinde yazar).")
        adres = input("Örnek 192.168.1.20 : ").strip()
        with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
            f.write(adres)
    if "://" not in adres:
        adres = "http://" + adres
    if ":" not in adres.split("://", 1)[1]:
        adres += ":5000"
    return adres.rstrip("/")


SUNUCU = ""  # program açılınca doldurulur


class TvIstegi(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_KLASORU, **kwargs)

    def log_message(self, *args):
        pass  # her isteği konsola yazma

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.sunucuya_aktar()
        return super().do_GET()  # "/" -> web/index.html

    def sunucuya_aktar(self):
        try:
            with urllib.request.urlopen(SUNUCU + self.path, timeout=5) as cevap:
                kod, tur, veri = cevap.status, cevap.headers.get("Content-Type"), cevap.read()
        except urllib.error.HTTPError as hata:
            kod, tur, veri = hata.code, hata.headers.get("Content-Type"), hata.read()
        except Exception as hata:
            print("Sunucuya ulaşılamadı:", hata)
            kod, tur, veri = 502, "application/json", b'{"hata": "sunucuya ulasilamadi"}'
        self.send_response(kod)
        self.send_header("Content-Type", tur or "application/octet-stream")
        self.send_header("Content-Length", str(len(veri)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(veri)


def tarayici_ac(url):
    """Edge varsa tam ekran (kiosk) açar, yoksa varsayılan tarayıcıyı kullanır."""
    for klasor in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        edge = os.path.join(klasor or "", "Microsoft", "Edge", "Application", "msedge.exe")
        if klasor and os.path.exists(edge):
            profil = os.path.join(os.environ.get("LOCALAPPDATA", PROGRAM_KLASORU), "DiyalizTV", "edge")
            subprocess.Popen([edge, "--kiosk", url, "--edge-kiosk-type=fullscreen",
                              "--no-first-run", f"--user-data-dir={profil}"])
            return
    webbrowser.open(url)


if __name__ == "__main__":
    for akis in (sys.stdout, sys.stderr):  # Windows konsolu Türkçe basamazsa çökmesin
        if akis and hasattr(akis, "reconfigure"):
            akis.reconfigure(errors="replace")
    SUNUCU = sunucu_adresi()
    yerel = ThreadingHTTPServer(("127.0.0.1", YEREL_PORT), TvIstegi)
    print(f"Sunucu: {SUNUCU}")
    print(f"Adres yanlışsa bu pencereyi kapatın, {AYAR_DOSYASI} dosyasını silin ve tekrar açın.")
    print("TV ekranını kapatmak için bu pencereyi kapatın.")
    tarayici_ac(f"http://127.0.0.1:{YEREL_PORT}/")
    yerel.serve_forever()
