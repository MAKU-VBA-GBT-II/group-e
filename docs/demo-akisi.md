# RetailE (Grup E) – Canlı Demo ve Ortak Anlatıcı Rehberi

Öğretim elemanının bilgisayarında rastgele anlatıcı seçimiyle yapılacak canlı demo için 4 üyenin ortak uçtan uca akış özetidir.

## 1. Tek Komutla Başlatma ve Araç Seçimi
* `python baslat.py` ile `.venv` otomatik kurulur ve web arayüzü açılır.
* Arayüzden öğretim elemanının bilgisayarında yüklü olan araç (`vibe`, `claude` veya `codex`) seçilir.

## 2. Modül Bazlı Anlatım Özeti
* **Çekirdek (`src/cekirdek_acp.py` – Emin Umut KILIÇ):** Seçilen ACP aracını `.venv` PATH ve `PYTHONUTF8=1` ile alt süreç olarak başlatır; izin isteklerini ve Ajan 1 -> Ajan 2 -> Ajan 3 mesaj zincirini yönetir.
* **Ajan 1 (`src/ajan1_canli.py` – Yaşar COŞKUN):** Canlı perakende ürün/fiyat verisini üretir, rakip fiyat bandıyla eşleştirir ve Ajan 2'ye yapılandırılmış çıktı verir.
* **Ajan 2 (`src/ajan2_analiz.py` & `src/arayuz_web.py` – Burak Talha DEMİR):** Kampanya ve marj analizini hesaplar, grafikleri oluşturur ve canlı ilerlemeyi web arayüzünde gösterir.
* **Ajan 3 (`src/ajan3_denetim.py` – Sena ÇİFTÇİ):** Şema, boş değer ve tutarlılık denetimi yapar; hata bulursa üst sınırlı geri bildirim döngüsüyle önceki ajana revizyon yaptırır, uygunsa oturumu onaylar.
