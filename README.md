# ✈ Ucuz Avrupa Bileti Takipçisi

GitHub Actions üzerinde **ücretsiz** çalışan otomatik uçak bileti fiyat takipçisi.
Belirlenen sıklıkta (varsayılan: her gün) İstanbul'dan Avrupa'ya en ucuz biletleri
tarar ve eşiğin altına düşen bir fırsat bulursa e-posta atar.

> **Not:** GitHub kalıcı bir sunucu çalıştırmaz. Buradaki "canlı" kurulum,
> GitHub Actions'ın zamanlanmış (cron) iş özelliğini bir takipçi gibi kullanır.

## Nasıl çalışır
1. **Inspiration Search** — origin'den en ucuz destinasyonları bulur.
2. **Izgara taraması** — (destinasyon × tarih) kombinasyonlarını gezip gerçek teklifleri toplar.
3. **Sıralama + uyarı** — en ucuzu eşik altındaysa e-posta gönderir.

## Kurulum

### 1. Amadeus API anahtarı al (ücretsiz)
[developers.amadeus.com](https://developers.amadeus.com) → hesap aç → **Self-Service** app oluştur →
**API Key** ve **API Secret**'ı kopyala.

### 2. Repoyu GitHub'a yükle
iMac terminalinde, bu klasörün içinde:

```bash
git init
git add .
git commit -m "İlk sürüm: ucuz Avrupa bileti takipçisi"
git branch -M main
git remote add origin https://github.com/KULLANICI_ADIN/ucuz-avrupa-bileti.git
git push -u origin main
```

(Önce GitHub'da `ucuz-avrupa-bileti` adıyla boş bir repo oluştur.)

### 3. Gizli anahtarları gir
GitHub repo sayfası → **Settings → Secrets and variables → Actions**

**Secrets** sekmesine (gizli):
- `AMADEUS_API_KEY`
- `AMADEUS_API_SECRET`
- `SMTP_USER` — Gmail adresin
- `SMTP_PASS` — Gmail **Uygulama Şifresi** (aşağıya bak)
- `MAIL_TO` — uyarının gideceği adres

**Variables** sekmesine (gizli değil, ayarlar):
- `ORIGIN` = `IST`
- `MAX_PRICE` = `250`
- `ALERT_THRESHOLD` = `200`
- `DESTINATIONS` = boş (otomatik) veya `CDG,BCN,FCO,BER,AMS`
- `AMADEUS_BASE` = `https://test.api.amadeus.com` (canlı veri için production'a çevir)

### 4. Gmail Uygulama Şifresi
Gmail'de **2 Adımlı Doğrulama** açık olmalı → Google Hesabı → Güvenlik →
Uygulama Şifreleri → 16 haneli şifreyi `SMTP_PASS` olarak kaydet.
(Normal Gmail şifren SMTP ile çalışmaz.)

### 5. Çalıştır
- **Settings → Actions → General**'da Actions'ı etkinleştir.
- **Actions** sekmesi → workflow → **Run workflow** ile elle test et.
- Sonrası cron'a göre otomatik çalışır.

## Yerel test (opsiyonel)
```bash
cp .env.example .env      # değerleri doldur
pip install -r requirements.txt
set -a; source .env; set +a
python flight_tracker.py
```

## Önemli notlar
- **Cron gecikmesi:** GitHub'ın zamanlanmış işleri yoğunlukta birkaç dakika–saat gecikebilir.
- **60 gün kuralı:** Repoda 60 gün hiç aktivite olmazsa zamanlanmış işler durur; commit atınca tekrar başlar.
- **Test vs. canlı veri:** Ücretsiz test katmanında veri sınırlıdır; gerçek fiyatlar için production anahtarı + `AMADEUS_BASE` gerekir.
- **Ücretsiz dakika:** Açık (public) repolarda Actions sınırsız; private repolarda aylık ücretsiz dakika kotası vardır (bu iş onu zorlamaz).
