# DroneGuard: Smart Drone Fleet and Mission Management API

CEN 3001 Advanced Computer Programming · Project 1

DroneGuard, sivil denetim görevlerini örnek verilerle takip eden bir sınıf projesidir. FastAPI istekleri karşılar, SQLModel veri modellerini tanımlar ve SQLite kayıtları `droneguard.db` dosyasında saklar. Telemetri ölçümleri Swagger üzerinden örnek veri olarak gönderilir.

## VS Code’da açma

ZIP’i çıkar. VS Code’da **File → Open Folder** ile doğrudan `main.py` dosyasını içeren klasörü aç. **Terminal → New Terminal** seç. Python 3.12 kullan.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --reload
```

Terminal açıkken tarayıcıda [Swagger](http://127.0.0.1:8000/docs) sayfasını aç.

## GitHub ve Codespaces

ZIP’ten çıkan dosyaları deponun ana dizinine ekle. GitHub’da **Code → Codespaces → Create codespace** ile terminal aç.

```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

**Ports** sekmesinden 8000 numaralı portu tarayıcıda aç. Açılan adresin sonuna `/docs` ekle.

## Swagger’da canlı demo

Her satırda **Try it out → Execute** kullan. Aşağıdaki örnek ID’ler yerine kendi yanıtlarındaki ID’leri gir.

| Adım | İstek | Giriş ve beklenen sonuç |
|---|---|---|
| 1 | GET / | Alan yok. 200 ve dokümantasyon adresleri. |
| 2 | POST /seed | Alan yok. Hazır kayıtlar eklenir. Tekrar çalıştırınca mevcut kayıtların değerleri korunur. |
| 3 | GET /drones ve GET /pilots | Falcon-1, Ayse Yilmaz ve diğer örnek kayıtları bul. |
| 4 | POST /drones | `{"name":"Demo-01","model":"Inspection Demo","max_flight_minutes":45,"payload_kg":1.5}` → 201. Yeni drone ID’sini not al. Prova sonrasında farklı isim kullan. |
| 5 | POST /pilots | `{"full_name":"Demo Pilot","license_no":"DEMO-PILOT-01","experience_years":3}` → 201. Yeni pilot ID’sini not al. Prova sonrasında farklı lisans numarası kullan. |
| 6 | POST /missions | `{"title":"Solar Panel Inspection","mission_type":"inspection","target_area":"Demo Solar Farm","planned_minutes":20,"drone_id":7,"pilot_id":4}` → 201 ve planned. 7 ve 4’ü gerçek ID’lerinle değiştir. Yeni görev ID’sini not al. |
| 7 | PATCH /drones/{drone_id} | Drone ID ve `{"battery":25}` → 200. Sonra POST /missions/{mission_id}/start → 400. |
| 8 | POST /drones/{drone_id}/charge | Drone ID. Pil 100 olur. Aynı görevi POST /missions/{mission_id}/start ile başlat → 200 ve in_progress. |
| 9 | POST /missions/{mission_id}/telemetry | Görev ID ve `{"battery":18,"altitude_m":30,"speed_kmh":12,"latitude":41.01,"longitude":28.97}` → 201 ve düşük pil uyarısı. |
| 10 | GET /missions/{mission_id}/telemetry | Görev ID. Ölçüm listesini göster. |
| 11 | POST /missions/{mission_id}/complete | Görev ID. 200 ve completed. Drone durumu charging olur. |
| 12 | GET /fleet/summary | Filo durumunu, tamamlanan görev sayısını ve düşük pilli drone’ları göster. |

## Sunumda anlatılacak kurallar

- **General** uygulama bilgisi ve demo verileri.
- **Drones** kayıt ekleme, listeleme, tek kayıt okuma, kısmi güncelleme, silme ve örnek şarj işlemi. `status=available`, `min_battery=50`, `offset=0` ve `limit=20` ile en fazla 20 müsait ve en az yüzde 50 pilli drone listelenir.
- **Pilots** pilot kaydı, listeleme, aktiflik filtresi, tek kayıt okuma, güncelleme ve silme. Kısmi güncelleme örneği `{"active":false}`.
- **Missions** görev oluşturma, filtreleme, detay, başlatma, tamamlama ve iptal. Görev önce `planned`, sonra `in_progress`, ardından `completed` veya `aborted` olur. Başlatmak için pil en az yüzde 30 olmalı.
- **Telemetry** örnek ölçüm kaydı ve geçmişi. Pil yüzde 20’nin altındaysa yanıt uyarı içerir.
- **Analytics** filo ve görev özeti. Görev bitince pil yüzde 50’nin altındaysa drone `charging` durumuna geçer.
- **Schemas** giriş alanları, veri tipleri, enum seçenekleri ve yanıt modelleri.

`201` kaydın oluşturulduğunu, `204` silmenin başarılı olduğunu, `400` iş kuralı reddini, `404` kaydın bulunamadığını, `409` kayıt çakışmasını ve `422` giriş doğrulama hatasını gösterir.

Görevler drone ve pilot ID’sine bağlanır. Telemetri kayıtları görev ID’sine bağlanır. Bu ilişkileri korumak için bir görev tarafından kullanılan drone veya pilot silinemez.
