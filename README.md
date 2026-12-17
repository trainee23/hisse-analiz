# Hisse ve Veri Analizi Web Uygulaması

CSV/Excel veri dosyaları veya veritabanındaki kayıtlar üzerinden hisse ve piyasa verilerinin yönetildiği, görselleştirildiği ve makine öğrenmesi modelleriyle gelecek gün fiyat tahminlerinin üretildiği **Full-Stack Web Uygulaması**.

## Mimari ve Kullanılan Teknolojiler

* **Backend & Web Framework:** Python, Django (`manage.py`, `analizapp`, `analiz` uygulaması, session ve rol bazlı erişim/onay akışı)
* **Veri İşleme & Veritabanı:** Django ORM, CSV içe/dışa aktarma (`csv`, `io`), Excel dışa aktarma (`openpyxl`), SQLite (`db.sqlite3` yerel geliştirme veritabanı)
* **Makine Öğrenmesi & Sayısal Hesaplama:** NumPy tabanlı zaman serisi pencereleme ve model karşılaştırma (`Linear Regression`, `Ridge`, `Lag KNN`, `Decision Tree`, `Random Forest`) ile `RMSE`, `R²` ve bağıl doğruluk metrikleri
* **Frontend:** HTML5, CSS3, Bootstrap, JavaScript ve veri görselleştirme/grafik görünümleri

## Temel Özellikler

* **CSV Yükleme ve Tablo Eşleştirme:** Yüklenen CSV dosyalarının başlık ve sütun yapısına göre ilgili tablolarla (`hisseler`, `madenler`, `tbldenmee`) eşleştirilerek veritabanına aktarılması
* **Veri Yönetimi ve Dışa Aktarma:** Sayfalama, ürün filtreleme, dinamik görünüm seçimi ve **CSV / Excel (`.xlsx`)** formatlarında dışa aktarma
* **Makine Öğrenmesi ile Tahmin:** Seçilen veri seti ve ürün/tarih filtrelerine göre geçmiş fiyat serilerinden model eğitimi, en düşük hatalı modelin seçilmesi ve ileriye dönük gün tahminlerinin üretilmesi
* **Grafik ve Analiz Ekranları:** Fiyat/hacim/değişim serilerinin grafik ekranlarında incelenmesi ve tahmin sonuçlarının tablo/grafik olarak sunulması
* **Kullanıcı ve Onay Akışı:** Kayıt, giriş/çıkış, yönetici onay durumu kontrolü ve rol bazlı yönlendirme

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8001
