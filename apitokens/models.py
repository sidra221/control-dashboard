import re
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


class ApiToken(models.Model):
    """توكن خارجي لعميل بيستخدم الـ webhook (مثلاً n8n/kie.ai) — مش مرتبط
    بحساب مستخدم، بس وسيلة تعريف + سقف استهلاك دوري.
    """

    class Period(models.TextChoices):
        DAILY = "daily", "يومياً"
        WEEKLY = "weekly", "أسبوعياً"
        MONTHLY = "monthly", "شهرياً"

    PERIOD_DAYS = {
        Period.DAILY: 1,
        Period.WEEKLY: 7,
        Period.MONTHLY: 30,
    }

    label = models.CharField(
        "الاسم",
        max_length=120,
        help_text="للتعريف بس (مثلاً اسم العميل أو الجهة) — مش مرتبط بحساب",
    )
    token = models.CharField("التوكن", max_length=64, unique=True, editable=False)
    image_quota = models.PositiveIntegerField("عدد الصور المسموح بها كل فترة")
    period = models.CharField(
        "الفترة", max_length=10, choices=Period.choices, default=Period.MONTHLY,
    )
    images_used = models.PositiveIntegerField("المستهلك بالفترة الحالية", default=0)
    chat_quota = models.PositiveIntegerField(
        "عدد المحادثات المسموح بها كل فترة",
        default=0,
        help_text="المحادثة = جلسة ودجت وحدة (session_id). 0 = بلا سقف (متاجر قديمة أو يدوية). الفترة نفسها فترة رصيد الصور.",
    )
    period_start = models.DateTimeField("بداية الفترة الحالية", default=timezone.now)
    is_active = models.BooleanField("فعّال", default=True)
    suspended_by_staff = models.BooleanField(
        "موقوف من قِبل الإدارة",
        default=False,
        help_text="يُضبط عند إيقاف الحساب من لوحة الإدارة، ويمنع إعادة تفعيله تلقائياً عند إعادة تثبيت التطبيق أو تجديد الاشتراك",
    )
    currency = models.CharField(
        "العملة", max_length=8, blank=True, default="",
        help_text="رمز العملة (مثلاً USD أو SAR) — بيتعبّى لحاله من Shopify",
    )
    store_info = models.TextField(
        "معلومات المتجر للمساعد",
        blank=True,
        help_text=(
            "الشحن، الإرجاع والاستبدال، دليل المقاسات، طرق الدفع... — المساعد بيعتمد عليها "
            "بالرد على الزبون. لو المتجر مربوط بـ Shopify بتتعبّى لحالها من سياسات المتجر."
        ),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="api_tokens",
        verbose_name="أنشأه",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    # مفتاح دخول بوابة التاجر: منخزّن مشفّر (sha256) — المفتاح نفسه بيظهر مرة وحدة بس عند توليده.
    # مفصول عن `token` لأنه مكتوب علناً بسكربت الويدجت بمتجر التاجر.
    portal_key_hash = models.CharField(max_length=64, blank=True, default="", db_index=True, editable=False)
    portal_key_created_at = models.DateTimeField(null=True, blank=True, editable=False)
    # موافقة التاجر على سياسة الخصوصية: أي نسخة ومتى — بنطلبها من جديد لما ننزّل نسخة جديدة.
    terms_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)
    terms_accepted_version = models.CharField(max_length=16, blank=True, default="", editable=False)
    # توزيع الرصيد بين زبائن التاجر: عدد التجارب الناجحة المسموحة لكل زبون كل 24 ساعة (0 = بلا حد).
    tryons_per_shopper = models.PositiveSmallIntegerField(default=3)
    # تنبيهات الرصيد: بنخزّن period_start اللي انرسل عنده التنبيه حتى ما نكرره بنفس الفترة.
    quota_alert_80_period = models.DateTimeField(null=True, blank=True, editable=False)
    quota_alert_100_period = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "توكن API"
        verbose_name_plural = "توكنات API"
        ordering = ["-created_at"]

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = self._generate_unique_token()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_unique_token():
        while True:
            candidate = secrets.token_urlsafe(32)
            if not ApiToken.objects.filter(token=candidate).exists():
                return candidate

    @property
    def period_days(self):
        return self.PERIOD_DAYS[self.period]

    def consume_quota(self, count=1):
        """بتخصم `count` صورة من رصيد الفترة الحالية (وبتصفّره إذا الفترة
        خلصت). لازم تُستدعى جوا select_for_update() حتى ما يصير تسابق.
        برجّع dict فيه ok/error أو ok/remaining.
        """
        from datetime import timedelta

        period_end = self.period_start + timedelta(days=self.period_days)
        if timezone.now() >= period_end:
            self.images_used = 0
            self.period_start = timezone.now()

        if self.images_used + count > self.image_quota:
            self.save(update_fields=["images_used", "period_start"])
            return {
                "ok": False,
                "error": "quota_exceeded",
                "remaining": max(self.image_quota - self.images_used, 0),
            }

        self.images_used += count
        self.save(update_fields=["images_used", "period_start"])
        return {
            "ok": True,
            "remaining": self.image_quota - self.images_used,
            "quota": self.image_quota,
            "period": self.period,
        }


# أشياء بتنلبس أو بتنحمل على الجسم — بس هي بتنفع معها تجربة اللبس بالصورة.
# (سنوبورد، شمع تزلج، بطاقة هدية... ما إلها معنى نجربها على صورة الزبون.)
WEARABLE_PATTERN = re.compile(
    r"\b(dress(es)?|gown|frock|shirts?|t-?shirts?|tee|tops?|blouses?|jackets?|coats?|hoodies?|"
    r"sweaters?|sweatshirts?|jumpers?|cardigans?|pants|trousers|jeans|shorts|skirts?|suits?|blazers?|"
    r"vests?|abayas?|thobes?|kaftans?|caftans?|jumpsuits?|corsets?|lingerie|swimwear|swimsuits?|"
    r"bikinis?|polos?|kimonos?|robes?|pajamas?|leggings|clothing|apparel|outfits?|"
    r"hats?|caps?|beanies?|scarf|scarves|hijabs?|gloves|sunglasses|glasses|eyewear|"
    r"bags?|handbags?|clutch(es)?|purses?|backpacks?|totes?|shoes?|sneakers?|boots?|heels|sandals?|"
    r"loafers?|watch(es)?|necklaces?|earrings?|bracelets?|jewel(le)?ry|belts?|ties?)\b"
    r"|فستان|فساتين|قميص|قمصان|تيشيرت|بلوزة|جاكيت|جاكيتات|معطف|جاكيت|هودي|كنزة|بنطلون|بنطال|جينز|"
    r"شورت|تنورة|بدلة|عباية|عبايات|ثوب|قفطان|جلابية|بيجامة|حجاب|شال|طاقية|قبعة|نظارة|شنطة|حقيبة|"
    r"حذاء|أحذية|جزمة|صندل|ساعة|عقد|حلق|اسوارة|أسوارة|إكسسوار|ملابس|لبس",
    re.IGNORECASE,
)


class MerchantAccount(models.Model):
    """حساب دخول التاجر لبوابته: رقم هاتف + كلمة مرور (مشفّرة). بيتسجّل برابط دعوة من الإدارة
    (ApiToken.portal_key_hash) أو بالتسجيل العام؛ وحساب واحد لكل متجر. merchant=None يعني حساب
    معلّق: لسا الإدارة ما ربطته بمتجر. phone_verified = التاجر أدخل كود OTP اللي انبعت لواتساب رقمه
    (PhoneOtp)؛ بدونه الحساب ما بيدخل أي صفحة غير صفحة التحقق."""

    merchant = models.OneToOneField(
        ApiToken, on_delete=models.CASCADE, related_name="portal_account", null=True, blank=True
    )
    name = models.CharField(max_length=120)
    # رقم دولي منظّم بصيغة +9665xxxxxxxx (مفرد بين الحسابات)
    phone = models.CharField(max_length=20, unique=True)
    password = models.CharField(max_length=128, editable=False)
    is_active = models.BooleanField(default=True)
    phone_verified = models.BooleanField(default=False)
    phone_verified_at = models.DateTimeField(null=True, blank=True)
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "حساب تاجر"
        verbose_name_plural = "حسابات التجار"

    def __str__(self):
        store = self.merchant.label if self.merchant_id else "—"
        return f"{self.name} ({self.phone}) → {store}"


class PhoneOtp(models.Model):
    """كود تحقق واتساب لحساب تاجر. الكود نفسه ما بينخزّن أبداً: بس HMAC-SHA256 (مفتاحه SECRET_KEY)
    على `<pk>:<code>`. صالح 10 دقايق و5 محاولات غلط بالكتير. consumed_at مليان = مستخدم أو
    مبطّل (أو إرسال فاشل: send_error مليان بدون message_id). message_id/status من LightOTP."""

    PURPOSE_VERIFY = "verify"        # توثيق رقم الحساب
    PURPOSE_SUBSCRIBE = "subscribe"  # كود الاشتراك: إدخاله بينشئ متجر للحساب
    PURPOSE_RESET = "reset"          # إعادة تعيين كلمة مرور منسية (حساب موثّق فقط)

    account = models.ForeignKey(MerchantAccount, on_delete=models.CASCADE, related_name="otps")
    purpose = models.CharField(max_length=16, default=PURPOSE_VERIFY)
    # اسم المتجر يلي انطلب عليه الاشتراك (بس لـ subscribe): بيصير اسم المتجر عند التفعيل
    store_name = models.CharField(max_length=100, blank=True)
    # رقم الحساب وقت الإرسال: التهدئة بتنحسب لكل رقم، وتغيّر الرقم بيبطل الكود القديم
    phone = models.CharField(max_length=20)
    code_hash = models.CharField(max_length=64, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    message_id = models.CharField(max_length=64, blank=True)
    # Pending / Sent / Delivered / Read / Failed / Deleted
    message_status = models.CharField(max_length=20, blank=True)
    send_error = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "رمز تحقق"
        verbose_name_plural = "رموز التحقق"
        indexes = [
            models.Index(fields=["phone", "created_at"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"OTP #{self.pk} ({self.message_status or 'unsent'})"


class Product(models.Model):
    """منتج واحد من كتالوج التاجر (ApiToken). لو التاجر بيرفع CSV يدوي، رفع
    ملف جديد بيعوّض كل منتجاته. لو مربوط بـ Shopify (انظر ShopifyConnection)،
    المنتجات بتتحدّث لحالها عبر webhooks وبيتعرّف عليها بـ external_id.
    """

    merchant = models.ForeignKey(
        ApiToken, on_delete=models.CASCADE, related_name="products",
    )
    external_id = models.CharField(
        "معرّف خارجي (Shopify)",
        max_length=64,
        blank=True,
        default="",
        help_text="معرّف المنتج بمصدره الخارجي (مثلاً Shopify) — فاضي لمنتجات CSV اليدوية",
    )
    sku = models.CharField("SKU", max_length=64)
    title = models.CharField("الاسم", max_length=255)
    description = models.TextField("الوصف", blank=True)
    price = models.DecimalField("السعر", max_digits=10, decimal_places=2)
    image_url = models.URLField("رابط الصورة", max_length=500)
    product_url = models.URLField("رابط المنتج", max_length=500, blank=True)
    category = models.CharField("الفئة", max_length=120, blank=True)
    tags = models.CharField("الوسوم", max_length=500, blank=True)
    compare_at_price = models.DecimalField(
        "السعر قبل التخفيض", max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="سعر أعلى حقيقي من المتجر — لو موجود، المنتج عليه تخفيض فعلي",
    )
    # {"Size": ["S", "M"], "Color": ["Black"]} — بس القيم المتوفرة فعلياً
    options = models.JSONField("الخيارات المتوفرة", default=dict, blank=True)
    in_stock = models.BooleanField("متوفر", default=True)
    variant_id = models.CharField(
        "معرّف النسخة (Shopify)", max_length=64, blank=True, default="",
        help_text="أول نسخة متوفرة — بتستخدم لإضافة المنتج للسلة مباشرة من الشات",
    )
    # متجه دلالي (embedding) لاختيار المنتجات الأقرب لطلب الزبون بالكتالوجات الكبيرة
    embedding = models.JSONField(null=True, blank=True, editable=False)
    embedding_source = models.CharField(max_length=64, blank=True, default="", editable=False)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        verbose_name = "منتج"
        verbose_name_plural = "منتجات الكتالوج"
        ordering = ["category", "title"]

    def __str__(self):
        return f"{self.title} ({self.merchant.label})"

    @property
    def tag_list(self):
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    @property
    def supports_tryon(self):
        """هل بينفع الزبون يجرّب هالمنتج على صورته؟ (ملابس وإكسسوارات بس)"""
        return bool(WEARABLE_PATTERN.search(f"{self.title} {self.category} {self.tags}"))


class SallaConnection(models.Model):
    """ربط تاجر (ApiToken) بمتجر سلة. بينعمل لحاله لما التاجر يركّب تطبيقنا من
    متجر تطبيقات سلة — سلة بتبعت التوكن بإشعار app.store.authorize.

    refresh_token بينستخدم مرة وحدة بس: استخدامه مرتين بيلغي الربط والتاجر
    لازم يعيد التركيب — لهيك التجديد دايماً جوا قفل على هالسطر.
    """

    merchant = models.OneToOneField(
        ApiToken, on_delete=models.CASCADE, related_name="salla_connection",
    )
    salla_merchant_id = models.CharField("رقم التاجر بسلة", max_length=32, unique=True)
    # جوال صاحب المتجر من سلة (E.164): حساب بوابة موثّق بنفس الرقم بينربط بهالمتجر لحاله
    owner_phone = models.CharField("جوال صاحب المتجر", max_length=20, blank=True, default="", db_index=True)
    store_name = models.CharField("اسم المتجر", max_length=255, blank=True, default="")
    store_domain = models.CharField("رابط المتجر", max_length=255, blank=True, default="")
    access_token = models.TextField(blank=True, default="")
    refresh_token = models.TextField(blank=True, default="")
    token_expires_at = models.DateTimeField(null=True, blank=True)
    scope = models.CharField(max_length=500, blank=True, default="")
    is_active = models.BooleanField("فعّال", default=True)
    last_synced_at = models.DateTimeField("آخر مزامنة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الربط", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ربط سلة"
        verbose_name_plural = "ربط سلة"

    def __str__(self):
        return f"{self.store_name or self.salla_merchant_id} ({self.merchant.label})"


class SallaSubscription(models.Model):
    """آخر حالة لاشتراك متجر سلة بباقاتنا. منفصل عن الربط لأنه إشعار الاشتراك
    ممكن يوصل قبل app.store.authorize (أو بعد إلغاء التطبيق)."""

    salla_merchant_id = models.CharField(max_length=32, unique=True)
    subscription_id = models.CharField(max_length=32, blank=True, default="")
    plan_name = models.CharField("الباقة", max_length=120, blank=True, default="")
    plan_type = models.CharField(max_length=32, blank=True, default="")
    price = models.CharField("السعر قبل الضريبة", max_length=32, blank=True, default="")
    is_trial = models.BooleanField("تجربة مجانية", default=False)
    is_active = models.BooleanField("الاشتراك فعّال", default=False)
    end_date = models.DateTimeField(null=True, blank=True)
    last_event = models.CharField(max_length=80, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "اشتراك سلة"
        verbose_name_plural = "اشتراكات سلة"

    def __str__(self):
        return f"{self.salla_merchant_id} — {self.plan_name or '-'}"


class ZidConnection(models.Model):
    """ربط تاجر (ApiToken) بمتجر زد. بينعمل لحاله بعد موافقة OAuth لما التاجر
    يفعّل تطبيقنا من متجر تطبيقات زد.

    زد بتعطي مفتاحين لازم ينبعتوا مع بعض بكل طلب: authorization (Bearer) و
    manager token. الـ refresh بيعيش سنة بس (أقصر من المفاتيح بسنتين) — لازم
    نجدّد على جدول، مش لما يفشل طلب.
    """

    merchant = models.OneToOneField(
        ApiToken, on_delete=models.CASCADE, related_name="zid_connection",
    )
    store_id = models.CharField("رقم المتجر بزد", max_length=32, unique=True)
    store_uuid = models.CharField(max_length=64, blank=True, default="", db_index=True)
    store_name = models.CharField("اسم المتجر", max_length=255, blank=True, default="")
    store_url = models.CharField("رابط المتجر", max_length=255, blank=True, default="")
    authorization_token = models.TextField(blank=True, default="")
    manager_token = models.TextField(blank=True, default="")
    refresh_token = models.TextField(blank=True, default="")
    token_expires_at = models.DateTimeField(null=True, blank=True)
    tokens_refreshed_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField("فعّال", default=True)
    webhooks_registered_at = models.DateTimeField(
        "تاريخ تسجيل إشعارات المتجر", null=True, blank=True,
        help_text="فارغ يعني أن تسجيل إشعارات المنتجات لم ينجح بعد، وستُعاد محاولته مع المزامنة الدورية",
    )
    last_synced_at = models.DateTimeField("آخر مزامنة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الربط", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ربط زد"
        verbose_name_plural = "ربط زد"

    def __str__(self):
        return f"{self.store_name or self.store_id} ({self.merchant.label})"


class ZidSubscription(models.Model):
    """آخر حالة لاشتراك متجر بباقاتنا على زد. منفصل عن الربط لأنه زد بتقبض
    وبتبعت app.market.subscription.active قبل ما التاجر يكمّل OAuth — يعني
    الاشتراك ممكن يوصل قبل ما يكون عنا ربط للمتجر."""

    store_id = models.CharField(max_length=32, unique=True)
    store_uuid = models.CharField(max_length=64, blank=True, default="", db_index=True)
    plan_id = models.CharField(max_length=32, blank=True, default="")
    plan_name = models.CharField("الباقة", max_length=120, blank=True, default="")
    plan_type = models.CharField(max_length=32, blank=True, default="")
    is_active = models.BooleanField("الاشتراك فعّال", default=False)
    end_date = models.DateTimeField(null=True, blank=True)
    last_event = models.CharField(max_length=80, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "اشتراك زد"
        verbose_name_plural = "اشتراكات زد"

    def __str__(self):
        return f"{self.store_id} — {self.plan_name or '-'}"


class ShopifyConnection(models.Model):
    """ربط حي بين تاجر (ApiToken) ومتجر Shopify حقيقي عبر تطبيق خاص
    (Custom App). الكتالوج بيتزامن أول مرة بالكامل، وبعدها بيتحدّث لحاله
    عبر webhooks (products/create|update|delete).
    """

    merchant = models.OneToOneField(
        ApiToken, on_delete=models.CASCADE, related_name="shopify_connection",
    )
    shop_domain = models.CharField(
        "نطاق متجر Shopify", max_length=255,
        help_text="مثال: my-store.myshopify.com",
    )
    client_id = models.CharField(
        "Client ID", max_length=255, blank=True, default="",
        help_text="لتطبيقات Dev Dashboard (من 2026) — المفتاح بيتجدّد لحاله",
    )
    access_token = models.CharField("Admin API Access Token", max_length=255, blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    primary_domain = models.CharField(
        "النطاق الأساسي للمتجر", max_length=255, blank=True, default="",
        help_text="الدومين اللي بيشوفه الزبون (مش myshopify) — لروابط المنتجات",
    )
    api_secret = models.CharField(
        "API Secret", max_length=255, blank=True, default="",
        help_text=(
            "من إعدادات التطبيق الخاص بـ Shopify — بيستخدم للتحقق من الـ webhooks. "
            "فاضي لمتاجر التطبيق العام (بنستخدم SHOPIFY_API_SECRET)."
        ),
    )
    # تثبيت التطبيق العام (OAuth): توكن منتهي (ساعة) + refresh token (90 يوم).
    refresh_token = models.CharField(max_length=255, blank=True, default="")
    refresh_token_expires_at = models.DateTimeField(null=True, blank=True)
    scopes = models.CharField(max_length=512, blank=True, default="")
    uninstalled_at = models.DateTimeField("تاريخ إلغاء التثبيت", null=True, blank=True)
    is_active = models.BooleanField("فعّال", default=True)
    last_synced_at = models.DateTimeField("آخر مزامنة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الربط", auto_now_add=True)

    class Meta:
        verbose_name = "ربط Shopify"
        verbose_name_plural = "ربط Shopify"

    def __str__(self):
        return f"{self.shop_domain} ({self.merchant.label})"


class ShopifySubscription(models.Model):
    """آخر حالة لاشتراك متجر بباقاتنا على Shopify (app_subscriptions/update).
    منفصل عن الربط حتى يوصل الحدث بأي ترتيب. الاسم = اسم الباقة (Free/Starter/Growth/Pro)."""

    shop_domain = models.CharField(max_length=255, unique=True)
    subscription_id = models.CharField(max_length=128, blank=True, default="")
    plan_name = models.CharField("الباقة", max_length=120, blank=True, default="")
    status = models.CharField(max_length=32, blank=True, default="")
    is_active = models.BooleanField("الاشتراك فعّال", default=False)
    last_event = models.CharField(max_length=80, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "اشتراك Shopify"
        verbose_name_plural = "اشتراكات Shopify"

    def __str__(self):
        return f"{self.shop_domain} — {self.plan_name or '-'} ({self.status or '-'})"


def generate_webhook_secret():
    return secrets.token_urlsafe(32)


class WooCommerceConnection(models.Model):
    """ربط تاجر (ApiToken) بمتجر WooCommerce (ووردبريس) عبر مفاتيح REST API
    (Consumer key/secret) بصلاحية Read/Write. الكتالوج بيتزامن أول مرة بالكامل،
    وبعدها بيتحدّث عبر webhooks المنتجات والطلبات اللي منسجّلها بالمتجر.

    webhook_secret منولّده نحن (مش مفتاح التاجر) وبيتبعت لـ WooCommerce كـ secret
    الـ webhooks — منه بنتحقق من توقيع كل إشعار.
    """

    merchant = models.OneToOneField(
        ApiToken, on_delete=models.CASCADE, related_name="woocommerce_connection",
    )
    site_url = models.CharField(
        "رابط المتجر", max_length=255,
        help_text="مثال: https://my-store.com (لازم https)",
    )
    consumer_key = models.CharField("Consumer key", max_length=255)
    consumer_secret = models.CharField("Consumer secret", max_length=255)
    webhook_secret = models.CharField(
        max_length=64, default=generate_webhook_secret, editable=False,
    )
    is_active = models.BooleanField("فعّال", default=True)
    last_synced_at = models.DateTimeField("آخر مزامنة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الربط", auto_now_add=True)
    # ربط عبر إضافة ووردبريس: SHA-256 لسر الإضافة (بيستخدمه الفصل). فاضي = ربط يدوي من الستاف.
    plugin_secret_hash = models.CharField(max_length=64, blank=True, default="", editable=False)

    class Meta:
        verbose_name = "ربط WooCommerce"
        verbose_name_plural = "ربط WooCommerce"

    def __str__(self):
        return f"{self.site_url} ({self.merchant.label})"


class WooConnectRequest(models.Model):
    """طلب ربط من إضافة ووردبريس: الإضافة بتفتح الطلب بـ site_url وسر خاص فيها (نحفظ بصمته)،
    وبترجع state عشوائي بيمرّ بـ WooCommerce (wc-auth) كـ user_id. الـ callback اللي بيحمل
    المفاتيح بيمرق بس إذا state موجود وما انتهت صلاحيته، فما حدا يقدر يزوّر ربط لمتجر غيره."""

    state = models.CharField(max_length=64, unique=True)
    site_url = models.CharField(max_length=255)
    secret_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


class DiscountCode(models.Model):
    """كود خصم يقدر المساعد الذكي يعرضه على زبون حاسم إنه رح يشتري —
    إدارته يدوية بالداشبورد، وصلاحيته الفعلية (نسبة الخصم، تاريخ الانتهاء...)
    محسوبة ومفعّلة عند التاجر بمتجره الحقيقي، احنا بس منعرضه بالمحادثة.
    """

    merchant = models.ForeignKey(
        ApiToken, on_delete=models.CASCADE, related_name="discount_codes",
    )
    code = models.CharField("الكود", max_length=64)
    description = models.CharField(
        "الوصف", max_length=255, blank=True,
        help_text="مثلاً: خصم 10% على كل المنتجات",
    )
    is_active = models.BooleanField("فعّال", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        verbose_name = "كود خصم"
        verbose_name_plural = "أكواد الخصم"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code} ({self.merchant.label})"


class Conversation(models.Model):
    """محادثة وحدة بالودجت — منسجّلها حتى التاجر يشوف شو صار، وحتى نقيس
    أداء المساعد بالبيع (عرض منتجات، إضافة للسلة، طلبات فعلية من Shopify).
    """

    merchant = models.ForeignKey(
        ApiToken, on_delete=models.CASCADE, related_name="conversations",
    )
    session_id = models.CharField(max_length=64, db_index=True)
    messages = models.JSONField(default=list)
    recommended_skus = models.JSONField(default=list)
    # منتجات ضغط عليها الزبون (سلة/شراء) من أي كرت، حتى كرت صفحة المنتج اللي مش من توصيات الشات.
    acted_skus = models.JSONField(default=list, blank=True)
    discount_code = models.CharField(max_length=64, blank=True, default="")
    tryons = models.PositiveIntegerField(default=0)
    buy_clicks = models.PositiveIntegerField(default=0)
    add_to_carts = models.PositiveIntegerField(default=0)
    # رقم سلة الزبون بالمنصة (سلة) — منه منعرف أي طلب إجا من هالمحادثة.
    platform_cart_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    order_id = models.CharField(max_length=64, blank=True, default="")
    order_total = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    order_currency = models.CharField(max_length=8, blank=True, default="")
    # وقت وصول الطلب (webhook) — منحتاجه لنحسب إذا الطلب صار ضمن مدة الإسناد بعد التجربة.
    order_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "محادثة"
        verbose_name_plural = "المحادثات"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["merchant", "session_id"], name="unique_conversation_per_session",
            )
        ]

    def __str__(self):
        return f"{self.merchant.label} — {self.session_id[:8]}"

    @property
    def converted(self):
        return bool(self.order_id)


class TryOnEvent(models.Model):
    """تجربة افتراضية وحدة (ناجحة أو فاشلة) — منسجّلها حتى نعرض إحصائيات التجارب
    ونسند الطلبات للتجارب. session_id هو نفس معرّف محادثة الودجت (ممكن يكون فاضي)."""

    merchant = models.ForeignKey(
        ApiToken, on_delete=models.CASCADE, related_name="tryon_events",
    )
    session_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    # معرّف الزبون الثابت (من localStorage بالمتصفح) وبصمة IP (sha256 مملّح) — لحد التجارب لكل زبون.
    shopper_id = models.CharField(max_length=64, blank=True, default="")
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    product = models.ForeignKey(
        "Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="tryon_events",
    )
    sku = models.CharField(max_length=64)
    success = models.BooleanField(default=True)
    error = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "تجربة افتراضية"
        verbose_name_plural = "التجارب الافتراضية"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["merchant", "created_at"]),
            models.Index(fields=["merchant", "shopper_id", "created_at"]),
            models.Index(fields=["merchant", "ip_hash", "created_at"]),
        ]

    def __str__(self):
        return f"{self.merchant.label} — {self.sku} — {'ok' if self.success else 'fail'}"


class QuotaReservation(models.Model):
    """حجز مؤقت لتجربة لبس قيد التوليد: بيتحسب من رصيد المتجر ومن حد الزبون لحد ما تخلص أو تفشل،
    فالتجارب المتزامنة ما بتتجاوز الرصيد. بينتهي لحاله (expires_at) لو انقطعت العملية."""

    merchant = models.ForeignKey(ApiToken, on_delete=models.CASCADE, related_name="quota_reservations")
    shopper_id = models.CharField(max_length=64, blank=True, default="")
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        verbose_name = "حجز رصيد"
        verbose_name_plural = "حجوزات الرصيد"
        indexes = [models.Index(fields=["merchant", "expires_at"])]


class RateBucket(models.Model):
    """عدّاد حد طلبات بنافذة ثابتة، بقاعدة البيانات (مو بذاكرة العملية) فبيشتغل صح مع أكتر من worker."""

    key = models.CharField(max_length=160, unique=True)
    window_start = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "عدّاد حد طلبات"
        verbose_name_plural = "عدّادات حد الطلبات"


class LlmUsage(models.Model):
    """استهلاك الشات (استدعاءات الـ LLM) لكل متجر باليوم — لنقيس كلفة الشات الفعلية."""

    merchant = models.ForeignKey(ApiToken, on_delete=models.CASCADE, related_name="llm_usage")
    day = models.DateField()
    calls = models.PositiveIntegerField(default=0)
    input_tokens = models.BigIntegerField(default=0)
    output_tokens = models.BigIntegerField(default=0)

    class Meta:
        verbose_name = "استهلاك الشات"
        verbose_name_plural = "استهلاك الشات"
        constraints = [models.UniqueConstraint(fields=["merchant", "day"], name="unique_llm_usage_per_day")]


class SizeChart(models.Model):
    """جدول مقاسات التاجر. category فاضية = الجدول العام لكل المنتجات، وإلا
    بيخص الفئة (مثلاً "فساتين") وبيتقدّم على العام."""

    merchant = models.ForeignKey(ApiToken, on_delete=models.CASCADE, related_name="size_charts")
    category = models.CharField("الفئة", max_length=120, blank=True, default="")
    chart = models.JSONField("المقاسات", default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "جدول مقاسات"
        verbose_name_plural = "جداول المقاسات"
        constraints = [
            models.UniqueConstraint(fields=["merchant", "category"], name="unique_size_chart_per_category"),
        ]

    def __str__(self):
        return f"{self.merchant.label} — {self.category or '*'}"
