# التحويل لدومين peplo-ai.com

الاسم المعتمد: **PEPLO**. الدومين القديم `control.datarecovery-sa.com` **لازم يضل شغّال بالتوازي** لحد ما كل سنيبت وتطبيق (زد/سلة) ينتقل للجديد — السنيبت اللي لصقناه ببوابة زد لسا بيشاور عليه.

حالة الدومين وقت الفحص (2026-12-17): مسجّل بأسماء خوادم الـ parking عند المسجّل (`*.dns-parking.com`) ولسا مش موجّه لسيرفرنا.

## 1) DNS وTLS (من صاحب حساب المسجّل / Cloudflare)
1. سجل `A` لـ `peplo-ai.com` (و`www` إذا بدكم) على IP سيرفر التطبيق (نفس سيرفر الدومين القديم). الـ IP مش مكتوب بالريبو عن قصد — بيجي من الستاف.
2. إذا بتستخدموا Cloudflare: انقلوا أسماء الخوادم (NS) للدومين إلى Cloudflare، وفعّلوا الـ proxy (نفس إعداد الدومين القديم).
3. شهادة TLS على nginx للدومين الجديد (أو Cloudflare Full/Strict).

## 2) nginx (على السيرفر)
- أضيفوا `peplo-ai.com` لـ `server_name` (أو block جديد بنفس الإعدادات: `X-Real-IP` و`X-Forwarded-Proto` و`Host` والـ timeouts الطويلة لتجربة اللبس — راجعوا OPERATIONS.md).
- **لا** تحوّلوا الدومين القديم بـ 301 هلق: الودجت وwebhooks بتستدعيه.

### أوامر جاهزة (تنفّذ بعد ما `dig +short peplo-ai.com` يرجّع IP السيرفر)
على السيرفر، الإعداد الحالي بـ `/etc/nginx/sites-enabled/control-dashboard` (block للدومين القديم فيه `/static/` وحد embed.js بكاش 5 دقائق وproxy لـ `127.0.0.1:8002`). أسهل طريقة: انسخوا الملف لملف جديد بنفس المحتوى باسم `peplo`، وبدّلوا `server_name` فقط، واحذفوا أسطر `ssl_*` اللي بيديرها certbot، ثم:
```bash
cp /etc/nginx/sites-enabled/control-dashboard /etc/nginx/sites-available/peplo
# عدّلوا peplo: server_name peplo-ai.com www.peplo-ai.com; وشيلوا أسطر listen 443/ssl_* والـ block تبع 301
ln -s /etc/nginx/sites-available/peplo /etc/nginx/sites-enabled/peplo
nginx -t && systemctl reload nginx
certbot --nginx -d peplo-ai.com -d www.peplo-ai.com
nginx -t && systemctl reload nginx
curl -sI https://peplo-ai.com/privacy/ | head -1
```
(إذا الدومين خلف Cloudflare proxy، شهادة certbot بتحتاج DNS مباشر أو تحدي DNS؛ أو استخدموا Cloudflare Full (strict) مع شهادة Origin.)

## 3) `.env` الإنتاج
```
DJANGO_ALLOWED_HOSTS=peplo-ai.com,control.datarecovery-sa.com,localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://peplo-ai.com,https://control.datarecovery-sa.com
SITE_BASE_URL=https://peplo-ai.com
PRODUCT_NAME=PEPLO
```
> `SITE_BASE_URL` بيبني روابط webhooks اللي بتنسجّل **من جديد** عند ربط متجر. الـ webhooks المسجّلة قبل هيك (Shopify/WooCommerce/زد) بتضل على الدومين القديم — لهيك لازم يضل شغّال.

بعد النشر: `check` ثم `collectstatic` ثم restart، وامسحوا كاش Cloudflare لـ `zid_snippet.js` و`salla_snippet.js`.

## 4) بوابة زد (تطبيق 8637) — بعد ما الدومين الجديد يرد 200
بتبويب «تفاصيل التطبيق» بدّلوا الأربع روابط: رابط التطبيق `/zid/app/`، التثبيت `/zid/install/`، الاستدعاء `/zid/callback/`، الخصوصية `/privacy/` — كلها على `https://peplo-ai.com`. وبدّلوا الاسم ووصف التطبيق من «Control/كنترول» إلى PEPLO.
وبسكربتات المتجر: حدّثوا السنيبت (`API_BASE`) من `static/apitokens/zid_snippet.js` الجديد. **متاجر زد المثبّتة أصلاً** لازم تتأكدوا إن السنيبت الجديد انتشر قبل ما تسكّروا الدومين القديم.
Webhook التطبيق: رابط جديد `https://peplo-ai.com/webhooks/zid/app/` بنفس الهيدر `X-Control-Secret`.

## 5) بوابة سلة
Webhook URL = `https://peplo-ai.com/webhooks/salla/`، وسنيبت التطبيق = `salla_snippet.js` الجديد.

## 6) التحقق
- `https://peplo-ai.com/privacy/` و`/terms/` و`/welcome/` بيفتحوا، `/static/apitokens/embed.js` بينزل.
- محادثة قصيرة بالودجت على متجر تجريبي عبر السنيبت الجديد.
- بعد ما كل شي ينتقل بأسبوعين: قرّروا إذا بدكم تسكّرون الدومين القديم.

## الحالة (2026-12-20)
- DNS (A لـ `peplo-ai.com` و`www`) موجّه للسيرفر. nginx (`/etc/nginx/sites-available/peplo`) وشهادة Let's Encrypt (تنتهي 2027-03-20، تجديد تلقائي) شغّالين. `.env` محدّث (ALLOWED_HOSTS وCSRF وSITE_BASE_URL وPRODUCT_NAME).
- سلة: رابط الـ webhook والسنيبت اتبدّلوا لـ `https://peplo-ai.com` (محفوظين ببوابة الشركاء).
- باقي: زد (بانتظار بيانات الشراكة)، شوبيفاي (بانتظار حساب الشركاء)، وكاش Cloudflare لو لزم.
- الدومين القديم لسا شغّال بالتوازي.
