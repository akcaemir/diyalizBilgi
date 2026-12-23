import json
import os
from datetime import datetime
from pathlib import Path
import requests
import urllib3
from dotenv import load_dotenv

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "")
API_KEY = os.getenv("API_KEY", "")
USE_MOCK_DATA = os.getenv("USE_MOCK_DATA", "true").lower() == "true"


def parse_seans_kaydi(item: dict) -> dict:
    """Swagger'dan gelen tek bir HastaViewModel JSON objesini uygulama formatına parse eder."""
    seans_tarihi_str = item.get("seansTarihi")
    seans_tarihi_obj = (
        datetime.fromisoformat(seans_tarihi_str) if seans_tarihi_str else None
    )

    return {
        "seans_ref_no": item.get("hastaSeansRefNo"),
        "hasta_no": item.get("hastaNo"),
        "hasta_adi": (item.get("hastaAdi") or "").strip(),
        "tedavi_ref_no": item.get("hastaTedaviRefNo"),
        "kabul_tarihi": item.get("kabulTarihi"),
        "seans_tarihi": seans_tarihi_obj.strftime("%Y-%m-%d") if seans_tarihi_obj else None,
        "vardiya": item.get("vardiyaTanimNo"),
        "seans_turu": item.get("seansTuru"),
        "statu": item.get("statu"),
    }


def get_hasta_seanslari(baslangic: str, bitis: str) -> list[dict]:
    """
    baslangic ve bitis formatı: 'YYYY-MM-DD' (örn: '2026-12-20', '2026-12-22')
    """
    if USE_MOCK_DATA:
        mock_path = Path(__file__).resolve().parent.parent / "mocks" / "hasta_seans_mock.json"
        with open(mock_path, "r", encoding="utf-8") as f:
            ham_liste = json.load(f)

        parse_edilmis = [parse_seans_kaydi(kayit) for kayit in ham_liste]
        return [
            k for k in parse_edilmis
            if k["seans_tarihi"] and baslangic <= k["seans_tarihi"] <= bitis
        ]

    if not API_BASE_URL or not API_KEY:
        raise ValueError(".env dosyasında API_BASE_URL veya API_KEY eksik!")

    url = f"{API_BASE_URL.rstrip('/')}/api/v1/Hastas"
    params = {
        "baslangic": baslangic,
        "bitis": bitis,
    }
    headers = {
        "Accept": "application/json",
        "X-API-Key": API_KEY,
    }

    response = requests.get(url, params=params, headers=headers, timeout=15, verify=False)
    response.raise_for_status()
    return [parse_seans_kaydi(kayit) for kayit in response.json()]