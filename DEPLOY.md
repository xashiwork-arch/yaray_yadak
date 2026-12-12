# راهنمای انتشار دائمی فروشگاه «یارا یدک» روی اینترنت

این پروژه با **Gunicorn + Flask + SQLite** برای انتشار مستقیم روی پلتفرم‌های ابری (لیارا، Render، Railway) یا سرور مجازی لینوکس (VPS) آماده شده است.

---

## روش ۱: انتشار روی لیارا (Liara — سریع و بدون تحریم داخل ایران)
فایل `liara.json` و `Procfile` آماده هستند.
1. در پنل لیارا یک برنامه با پلتفرم **Python** و نام `yara-yadak` (یا نام دلخواه در `liara.json`) بسازید.
2. در بخش **دیسک‌ها (Disks)** یک دیسک با نام `yara-data` بسازید و در متغیرهای محیطی برنامه این دو مقدار را ثبت کنید:
   - `YARA_DATA_DIR=data`
   - `YARA_SECRET_KEY=<یک-رشته-تصادفی-طولانی>`
3. با نصب Liara CLI یا اتصال به GitHub مستقیماً دیپلوی کنید:
   ```bash
   liara deploy
   ```
   سایت شما به صورت دائمی با HTTPS آماده می‌شود و دیتابیس + تصاویر استعلام روی دیسک `data/` ذخیره می‌مانند.

---

## روش ۲: انتشار رایگان روی Render (از طریق GitHub)
فایل `render.yaml` آماده است.
1. پوشه پروژه را روی یک مخزن GitHub قرار دهید (`git push`).
2. در سایت **render.com** گزینه **New → Blueprint** را بزنید و مخزن را انتخاب کنید.
3. Render به صورت خودکار `requirements.txt`، دستور `gunicorn` و مسیر سلامت `/healthz` را خوانده و لینک HTTPS دائمی می‌دهد.

---

## روش ۳: انتشار روی سرور لینوکس (VPS Ubuntu) یا Docker
### با Docker:
```bash
docker build -t yara-yadak .
docker run -d -p 8000:8000 -v $(pwd)/yara_data:/app/data --name yara-yadak yara-yadak
```

### بدون Docker (با Python + Gunicorn):
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export YARA_DATA_DIR=/var/lib/yara-yadak
export YARA_SECRET_KEY="change-this-secret"
.venv/bin/gunicorn wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4
```
سپس Nginx را به عنوان Reverse Proxy به `http://127.0.0.1:8000` متصل کرده و با Certbot گواهی SSL بگیرید.
