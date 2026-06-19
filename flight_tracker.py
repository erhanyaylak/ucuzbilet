"""
Ucuz Avrupa Bileti Takipçisi
============================
GitHub Actions (cron) ile otomatik çalışacak şekilde tasarlandı.
Tüm yapılandırma ortam değişkenlerinden (GitHub Secrets / yerel .env) okunur;
ANAHTARLAR ASLA koda gömülmez.

Çalışma mantığı:
  A) Inspiration Search ile origin'den en ucuz destinasyonları bul.
  B) (destinasyon × tarih) ızgarasını gez, gerçek teklifleri topla.
  C) Fiyata göre sırala; en ucuzu ALERT_THRESHOLD altındaysa e-posta at.
"""

import os
import smtplib
import requests
from email.message import EmailMessage
from datetime import date, timedelta
from itertools import product

# ============================================================
# YAPILANDIRMA — ortam değişkenlerinden
# ============================================================
API_KEY    = os.environ["AMADEUS_API_KEY"]
API_SECRET = os.environ["AMADEUS_API_SECRET"]
BASE       = os.environ.get("AMADEUS_BASE", "https://test.api.amadeus.com")

ORIGIN          = os.environ.get("ORIGIN", "IST")
CURRENCY        = os.environ.get("CURRENCY", "EUR")
ADULTS          = int(os.environ.get("ADULTS", "1"))
MAX_PRICE       = float(os.environ.get("MAX_PRICE", "250"))
ALERT_THRESHOLD = float(os.environ.get("ALERT_THRESHOLD", str(MAX_PRICE)))
DAYS_AHEAD      = int(os.environ.get("DAYS_AHEAD", "14"))   # bugünden kaç gün sonra başlasın
DAYS_TO_SCAN    = int(os.environ.get("DAYS_TO_SCAN", "21")) # kaç günlük pencere taransın
_tl             = os.environ.get("TRIP_LENGTH", "").strip()
TRIP_LENGTH     = int(_tl) if _tl else None                 # boş = tek yön
DESTINATIONS    = [d.strip() for d in os.environ.get("DESTINATIONS", "").split(",") if d.strip()]

# E-posta (opsiyonel; boşsa sadece log'a yazar)
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASS = os.environ.get("SMTP_PASS")
MAIL_TO   = os.environ.get("MAIL_TO", SMTP_USER or "")


# ============================================================
# 1. KİMLİK DOĞRULAMA
# ============================================================
def get_token():
    r = requests.post(
        f"{BASE}/v1/security/oauth2/token",
        data={
            "grant_type": "client_credentials",
            "client_id": API_KEY,
            "client_secret": API_SECRET,
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


# ============================================================
# 2. GENİŞ TARAMA — en ucuz destinasyonlar
# ============================================================
def inspiration_search(token, max_price):
    h = {"Authorization": f"Bearer {token}"}
    params = {"origin": ORIGIN, "maxPrice": int(max_price)}
    r = requests.get(f"{BASE}/v1/shopping/flight-destinations",
                     headers=h, params=params, timeout=30)
    if r.status_code != 200:
        return []
    out = [{"dest": d["destination"], "price": float(d["price"]["total"])}
           for d in r.json().get("data", [])]
    return sorted(out, key=lambda x: x["price"])


# ============================================================
# 3. DETAYLI TARAMA — rota + tarih için gerçek teklif
# ============================================================
def offer_search(token, dest, dep_date):
    h = {"Authorization": f"Bearer {token}"}
    params = {
        "originLocationCode":      ORIGIN,
        "destinationLocationCode": dest,
        "departureDate":           dep_date.isoformat(),
        "adults":                  ADULTS,
        "currencyCode":            CURRENCY,
        "max":                     3,
        "nonStop":                 "false",
    }
    if TRIP_LENGTH:
        params["returnDate"] = (dep_date + timedelta(days=TRIP_LENGTH)).isoformat()

    r = requests.get(f"{BASE}/v2/shopping/flight-offers",
                     headers=h, params=params, timeout=30)
    if r.status_code != 200:
        return None
    data = r.json().get("data", [])
    if not data:
        return None
    cheapest = min(data, key=lambda o: float(o["price"]["total"]))
    return {
        "dest":    dest,
        "date":    dep_date.isoformat(),
        "price":   float(cheapest["price"]["total"]),
        "airline": cheapest["validatingAirlineCodes"][0],
        "stops":   len(cheapest["itineraries"][0]["segments"]) - 1,
    }


# ============================================================
# 4. E-POSTA UYARISI
# ============================================================
def send_email(subject, body):
    if not (SMTP_USER and SMTP_PASS and MAIL_TO):
        print("E-posta yapılandırılmadı (SMTP_USER/SMTP_PASS/MAIL_TO eksik); atlanıyor.")
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = MAIL_TO
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(SMTP_USER, SMTP_PASS)
        s.send_message(msg)
    print(f"Uyarı e-postası gönderildi -> {MAIL_TO}")


# ============================================================
# 5. ANA AKIŞ
# ============================================================
def main():
    token = get_token()
    start = date.today() + timedelta(days=DAYS_AHEAD)
    results = []

    if DESTINATIONS:
        dests = DESTINATIONS
    else:
        print("Inspiration Search...")
        insp = inspiration_search(token, MAX_PRICE)
        dests = [r["dest"] for r in insp[:10]] or ["CDG", "BCN", "FCO", "BER", "AMS", "PRG", "VIE"]
    print(f"Taranacak destinasyonlar: {', '.join(dests)}")

    dates = [start + timedelta(days=i) for i in range(DAYS_TO_SCAN)]
    for dest, d in product(dests, dates):
        res = offer_search(token, dest, d)
        if res and res["price"] <= MAX_PRICE:
            results.append(res)

    results.sort(key=lambda x: x["price"])

    print(f"\n=== EN UCUZ {min(20, len(results))} SONUÇ ({date.today()}) ===")
    for r in results[:20]:
        print(f"{r['price']:>7.0f} {CURRENCY} | {ORIGIN}->{r['dest']} | "
              f"{r['date']} | {r['airline']} | {r['stops']} aktarma")

    # Eşik altı fırsat varsa uyar
    if results and results[0]["price"] <= ALERT_THRESHOLD:
        best = results[:5]
        lines = [f"{r['price']:.0f} {CURRENCY} | {ORIGIN}->{r['dest']} | "
                 f"{r['date']} | {r['airline']} | {r['stops']} aktarma" for r in best]
        body = ("Eşik altı bilet bulundu!\n\n" + "\n".join(lines) +
                "\n\nKaynak: Amadeus API üzerinden otomatik takip.")
        send_email(f"✈ Ucuz bilet: {results[0]['price']:.0f} {CURRENCY} "
                   f"{ORIGIN}->{results[0]['dest']}", body)
    else:
        print("\nEşik altı fırsat yok; e-posta atılmadı.")


if __name__ == "__main__":
    main()
