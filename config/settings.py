from pathlib import Path
import json
import os

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-dev-only-change-me",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

# بيستخدم لبناء عنوان الـ webhook اللي منسجله عند Shopify — لازم يكون
# عنوان حقيقي يوصله إنترنت (https://...)، مش localhost.
SITE_BASE_URL = os.environ.get("SITE_BASE_URL", "http://localhost:8000").strip().rstrip("/")

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if origin.strip()
]

# nginx بينهي الـ TLS وبيمرّر الطلب لجانغو على http.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

if not DEBUG:
    # الداشبورد بالإنتاج على HTTPS بس — الكوكيز ما بتنبعت على http عادي.
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # 30 يوم، وبدون includeSubDomains حتى ما نأثر على باقي مواقع الدومين.
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "2592000"))
    # التحويل من http لـ https بيصير بـ nginx. لو فعّلناه بجانغو كمان، أي خدمة
    # داخلية بتحكي مع gunicorn مباشرة على 127.0.0.1 (مثلاً n8n) رح تاخد 301.
    SILENCED_SYSTEM_CHECKS = ["security.W008"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apitokens",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "apitokens" / "templates"],  # override قوالب admin بهوية PEPLO
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apitokens.context_processors.language",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

POSTGRES_DB = os.environ.get("POSTGRES_DB", "").strip()

if POSTGRES_DB:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": POSTGRES_DB,
            "USER": os.environ.get("POSTGRES_USER", ""),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("POSTGRES_CONN_MAX_AGE", "60")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ar"
TIME_ZONE = "Asia/Amman"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# "anthropic" (افتراضي) أو "openai" أو "gemini" — أي مفتاح يوصل أول،
# منحط اسم المزوّد هون بدون ما نلمس كود الشات أبداً.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "anthropic").strip()

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929")

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")
OPENAI_REASONING_EFFORT = os.environ.get("OPENAI_REASONING_EFFORT", "").strip()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

KIEAI_API_KEY = os.environ.get("KIEAI_API_KEY", "").strip()

# توكن التاجر الوهمي يلي بيعرض متجر الديمو (/demo/) — متجر تجريبي منفرجي فيه
# ويدجت الشات كأنه مركّب على متجر حقيقي. فاضي = صفحات /demo/ بترجع 404.
DEMO_STORE_KEY = os.environ.get("DEMO_STORE_KEY", "").strip()

# تطبيق سلة (من بوابة الشركاء portal.salla.partners). التاجر بيركّب التطبيق،
# وسلة بتبعتلنا التوكن بإشعار app.store.authorize (Easy Mode).
SALLA_APP_ID = os.environ.get("SALLA_APP_ID", "").strip()
SALLA_CLIENT_ID = os.environ.get("SALLA_CLIENT_ID", "").strip()
SALLA_CLIENT_SECRET = os.environ.get("SALLA_CLIENT_SECRET", "").strip()
SALLA_WEBHOOK_SECRET = os.environ.get("SALLA_WEBHOOK_SECRET", "").strip()
# رصيد صور التجربة لحساب التاجر اللي بينعمل لحاله عند التركيب — لحد ما تتحدد الباقات.
SALLA_DEFAULT_IMAGE_QUOTA = int(os.environ.get("SALLA_DEFAULT_IMAGE_QUOTA", "10"))
# رصيد المحادثات الشهري (باقة Free = 100). 0 = بلا سقف.
SALLA_DEFAULT_CHAT_QUOTA = int(os.environ.get("SALLA_DEFAULT_CHAT_QUOTA", "100"))

# أرصدة باقات سلة. المفتاح اسم الباقة (plan_name) بدون حساسية للأحرف، أو سعرها
# قبل الضريبة كرقم ("20" أو "14.99") لأنه plan_name ممكن يوصل فاضي بإشعارات سلة.
SALLA_PLAN_QUOTAS = json.loads(
    os.environ.get("SALLA_PLAN_QUOTAS", "") or '{"Free": 10, "Starter": 100, "Growth": 300, "Pro": 1000}'
)
SALLA_PLAN_CHAT_QUOTAS = json.loads(
    os.environ.get("SALLA_PLAN_CHAT_QUOTAS", "")
    or '{"Free": 100, "Starter": 1000, "Growth": 3000, "Pro": 10000,'
    ' "مجانية": 100, "ستارتر": 1000, "جروث": 3000, "برو": 10000}'
)

# تطبيق زد (من بوابة الشركاء partner.zid.sa ← General settings ← API keys).
# التاجر بيضغط "تفعيل" بزد ← /zid/install/ ← موافقة OAuth ← /zid/callback/.
ZID_CLIENT_ID = os.environ.get("ZID_CLIENT_ID", "").strip()
ZID_CLIENT_SECRET = os.environ.get("ZID_CLIENT_SECRET", "").strip()
ZID_WEBHOOK_SECRET = os.environ.get("ZID_WEBHOOK_SECRET", "").strip()
ZID_DEFAULT_IMAGE_QUOTA = int(os.environ.get("ZID_DEFAULT_IMAGE_QUOTA", "10"))
ZID_DEFAULT_CHAT_QUOTA = int(os.environ.get("ZID_DEFAULT_CHAT_QUOTA", "100"))
# ربط WooCommerce من إضافة ووردبريس: الباقة المجانية (الدفع/الترقية خارج المنصة، بيعدّلها الستاف).
WOO_DEFAULT_IMAGE_QUOTA = int(os.environ.get("WOO_DEFAULT_IMAGE_QUOTA", "10"))
WOO_DEFAULT_CHAT_QUOTA = int(os.environ.get("WOO_DEFAULT_CHAT_QUOTA", "100"))
ZID_PLAN_CHAT_QUOTAS = json.loads(
    os.environ.get("ZID_PLAN_CHAT_QUOTAS", "")
    or '{"Free": 100, "Starter": 1000, "Growth": 3000, "Pro": 10000,'
    ' "مجانية": 100, "ستارتر": 1000, "جروث": 3000, "برو": 10000}'
)
# رصيد صور التجربة الشهري لكل باقة بزد — المفتاح اسم الباقة (plan_name) أو رقمها
# (plan_id) متل ما بتطلع ببوابة الشركاء. مؤقت لحد ما تتحدد الباقات النهائية.
ZID_PLAN_QUOTAS = json.loads(
    os.environ.get("ZID_PLAN_QUOTAS", "")
    or '{"Free": 10, "Starter": 100, "Growth": 300, "Pro": 1000,'
    ' "مجانية": 10, "ستارتر": 100, "جروث": 300, "برو": 1000}'
)

# تطبيق Shopify العام (Dev Dashboard / Partner). الـ secret بيوقّع webhooks التطبيق
# وطلبات OAuth. فاضي = نقاط التطبيق العام بترجع 503 (الربط اليدوي القديم مش متأثر).
SHOPIFY_CLIENT_ID = os.environ.get("SHOPIFY_CLIENT_ID", "").strip()
SHOPIFY_API_SECRET = os.environ.get("SHOPIFY_API_SECRET", "").strip()
SHOPIFY_SCOPES = os.environ.get("SHOPIFY_SCOPES", "read_products,read_orders,read_legal_policies").strip()
SHOPIFY_DEFAULT_IMAGE_QUOTA = int(os.environ.get("SHOPIFY_DEFAULT_IMAGE_QUOTA", "10"))
SHOPIFY_DEFAULT_CHAT_QUOTA = int(os.environ.get("SHOPIFY_DEFAULT_CHAT_QUOTA", "100"))
# الباقات بحسب الاسم متل ما بتتعرّف ببوابة Shopify (docs/PRICING.md).
SHOPIFY_PLAN_QUOTAS = json.loads(
    os.environ.get("SHOPIFY_PLAN_QUOTAS", "") or '{"Free": 10, "Starter": 100, "Growth": 300, "Pro": 1000}'
)
SHOPIFY_PLAN_CHAT_QUOTAS = json.loads(
    os.environ.get("SHOPIFY_PLAN_CHAT_QUOTAS", "")
    or '{"Free": 100, "Starter": 1000, "Growth": 3000, "Pro": 10000,'
    ' "مجانية": 100, "ستارتر": 1000, "جروث": 3000, "برو": 10000}'
)

# إيميل الدعم اللي بيظهر بصفحة سياسة الخصوصية (/privacy/).
SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL", "").strip()
# رقم واتساب التواصل (بصيغة دولية بدون +) — بيظهر بالصفحة التسويقية /welcome/.
SUPPORT_WHATSAPP = os.environ.get("SUPPORT_WHATSAPP", "966530307054").strip()
# صفحة الشروط والأحكام (/terms/): اسم المنتج، واسم الشركة والقانون الحاكم (فاضي = ما بيظهروا).
PRODUCT_NAME = os.environ.get("PRODUCT_NAME", "PEPLO").strip() or "PEPLO"
TERMS_COMPANY_NAME = os.environ.get("TERMS_COMPANY_NAME", "").strip()
TERMS_GOVERNING_LAW = os.environ.get("TERMS_GOVERNING_LAW", "").strip()
# نسخ إنجليزية للنسخة الإنجليزية من الصفحة (فاضي = بيرجع للنص العربي).
TERMS_COMPANY_NAME_EN = os.environ.get("TERMS_COMPANY_NAME_EN", "").strip()
TERMS_GOVERNING_LAW_EN = os.environ.get("TERMS_GOVERNING_LAW_EN", "").strip()
# هيدر عنوان الزبون الحقيقي لحد محاولات دخول التاجر (مثلاً HTTP_X_REAL_IP خلف nginx). فاضي = REMOTE_ADDR.
PORTAL_CLIENT_IP_HEADER = os.environ.get("PORTAL_CLIENT_IP_HEADER", "").strip()

# LightOTP: كود التحقق بيروح عبر /SendMessage (قالب LightOTP نفسه، بدون templateId) — المفتاح من البيئة فقط.
LIGHTOTP_API_KEY = os.environ.get("LIGHTOTP_API_KEY", "").strip()
# اختياري: بس لرسائل الخدمة بقوالبنا (SendUtilityMessage). مو مطلوب للـ OTP.
LIGHTOTP_TEMPLATE_ID = os.environ.get("LIGHTOTP_TEMPLATE_ID", "").strip()
# رمز البلد الافتراضي لمكتبة phonenumbers (الأرقام المحلية بدون +)
LIGHTOTP_DEFAULT_REGION = os.environ.get("LIGHTOTP_DEFAULT_REGION", "").strip() or "SA"
# قناة إرسال كود التحقق: "lightotp" (الافتراضي) أو "console" (تطوير محلي بس: بيسجّل الكود بالـ log وما
# بيرسل شي، ومرفوض لو DEBUG=False). سقف عام لعدد الرسائل بالساعة لحماية الرصيد.
PORTAL_OTP_BACKEND = os.environ.get("PORTAL_OTP_BACKEND", "").strip().lower() or "lightotp"
PORTAL_OTP_MAX_SENDS_PER_HOUR = int(os.environ.get("PORTAL_OTP_MAX_SENDS_PER_HOUR", "120"))
# سقف الحسابات المعلّقة (بدون متجر) من التسجيل العام: فوقه بنرفض التسجيل الجديد.
PORTAL_MAX_PENDING_ACCOUNTS = int(os.environ.get("PORTAL_MAX_PENDING_ACCOUNTS", "500"))
# رصيد صور التجربة الشهري للمتجر اللي بينشئه التاجر بنفسه بكود الاشتراك (لحد ما تصير في باقات مدفوعة).
PORTAL_TRIAL_IMAGE_QUOTA = int(os.environ.get("PORTAL_TRIAL_IMAGE_QUOTA", "10"))
PORTAL_TRIAL_CHAT_QUOTA = int(os.environ.get("PORTAL_TRIAL_CHAT_QUOTA", "100"))
# سقف المتاجر التجريبية اللي بتنعمل بكود الاشتراك بآخر 24 ساعة (حماية رصيد الصور والواتساب). فوقه ما منرسل كود.
PORTAL_MAX_TRIAL_STORES_PER_DAY = int(os.environ.get("PORTAL_MAX_TRIAL_STORES_PER_DAY", "30"))

# ===== توزيع رصيد التاجر بين زبائنه =====
# حد IP للتجارب = هالمضاعف × حد الزبون (الـIP ممكن يكون مشترك: شبكة جوال أو مكتب).
TRYON_IP_LIMIT_MULTIPLIER = int(os.environ.get("TRYON_IP_LIMIT_MULTIPLIER", "3"))
# سقف يومي للمتجر = هالنسبة من رصيد الفترة (بحد أدنى QUOTA_DAILY_MIN) — حتى بوت ما يخلّص الشهر بساعة.
QUOTA_DAILY_SHARE = float(os.environ.get("QUOTA_DAILY_SHARE", "0.2"))
QUOTA_DAILY_MIN = int(os.environ.get("QUOTA_DAILY_MIN", "5"))
# حجز الرصيد أثناء التوليد بينتهي لحاله بعد هالمدة لو انقطعت العملية.
QUOTA_RESERVATION_TTL_SECONDS = int(os.environ.get("QUOTA_RESERVATION_TTL_SECONDS", "180"))
# حد عادل للشات لكل زبون باليوم (الشات مشمول بسعر الاشتراك فما بيستهلك من الرصيد).
CHAT_MAX_MESSAGES_PER_SHOPPER_DAY = int(os.environ.get("CHAT_MAX_MESSAGES_PER_SHOPPER_DAY", "150"))
# سقف رسائل الشات لكل متجر باليوم (يحدّ كلفة الـLLM)؛ بعده الودجت بيرد برسالة ثابتة بلا استدعاء.
# سقف رسائل الجلسة الوحدة (7 أيام) للمتاجر اللي إلها رصيد محادثات: بدونه جلسة وحدة بتبقى "محادثة" للأبد.
CHAT_MAX_MESSAGES_PER_CONVERSATION = int(os.environ.get("CHAT_MAX_MESSAGES_PER_CONVERSATION", "60"))
CHAT_MAX_MESSAGES_PER_STORE_DAY = int(os.environ.get("CHAT_MAX_MESSAGES_PER_STORE_DAY", "2000"))
# حدود الطلبات (نافذة ثابتة): اسم الحد ← (عدد الطلبات، مدة النافذة بالثواني).
RATE_LIMITS = {
    "tryon_ip": (6, 60),
    "tryon_token": (60, 60),
    "chat_ip": (20, 60),
    "chat_ip_hour": (200, 3600),
    "chat_token": (1000, 60),
    "event_ip": (60, 60),
    "pageproduct_ip": (30, 60),
}
# قالب واتساب Utility (من لوحة LightOTP) لتنبيه التاجر بالرصيد: 3 متغيّرات body: اسم المتجر، النسبة، المتبقي.
LIGHTOTP_QUOTA_ALERT_TEMPLATE_ID = os.environ.get("LIGHTOTP_QUOTA_ALERT_TEMPLATE_ID", "").strip()
# مدة الاحتفاظ ببيانات الزبائن (المحادثات، التجارب، استهلاك الشات) بالأيام؛ الأقدم بيحذفه purge_old_data.
DATA_RETENTION_DAYS = int(os.environ.get("DATA_RETENTION_DAYS", "365"))

