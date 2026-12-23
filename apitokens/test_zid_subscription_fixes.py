import json
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from .models import ApiToken, ZidConnection, ZidSubscription
from .services import zid as zid_service


@override_settings(
    ZID_WEBHOOK_SECRET="zid-hook-secret",
    ZID_PLAN_QUOTAS={"Pro": 1000, "Starter": 100},
    ZID_PLAN_CHAT_QUOTAS={"Pro": 5000, "Starter": 500},
    ZID_DEFAULT_IMAGE_QUOTA=10,
    ZID_DEFAULT_CHAT_QUOTA=100,
)
class ZidSubscriptionFixesTests(TestCase):
    def setUp(self):
        self.merchant = ApiToken.objects.create(label="متجر", image_quota=10, images_used=3)
        self.connection = ZidConnection.objects.create(
            merchant=self.merchant, store_id="507530", store_uuid="u1",
            authorization_token="A", manager_token="M", refresh_token="R",
        )

    def event(self, name, **extra):
        future = (timezone.now() + timedelta(days=30)).isoformat()
        payload = dict({"store_id": 507530, "store_uuid": "u1", "plan_name": "Pro", "plan_id": 1,
                        "plan_type": "Paid", "end_date": future, "event_name": name}, **extra)
        return self.client.post("/webhooks/zid/app/", data=json.dumps(payload),
                                content_type="application/json", HTTP_X_CONTROL_SECRET="zid-hook-secret")

    # 1) مطابقة اسم الباقة بدون حساسية للأحرف/المسافات + تحذير للمجهول
    def test_plan_name_matches_case_and_whitespace_insensitively(self):
        self.event("app.market.subscription.active", plan_name=" pro ")
        self.merchant.refresh_from_db()
        self.assertEqual((self.merchant.image_quota, self.merchant.chat_quota), (1000, 5000))

    def test_unknown_plan_logs_warning_and_uses_default(self):
        with self.assertLogs("apitokens.services.zid", level="WARNING") as logs:
            self.event("app.market.subscription.active", plan_name="Mystery", plan_id=9)
        self.assertTrue(any("zid_unknown_plan" in line for line in logs.output))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 10)

    # 2) شبكة أمان للانتهاء
    def test_sweep_expires_overdue_subscription_and_disables_merchant(self):
        self.event("app.market.subscription.active")
        ZidSubscription.objects.filter(store_id="507530").update(
            end_date=timezone.now() - timedelta(days=3))
        out = StringIO()
        call_command("expire_zid_subscriptions", stdout=out)
        self.assertIn("expired 1", out.getvalue())
        self.merchant.refresh_from_db()
        self.assertFalse(self.merchant.is_active)
        self.assertFalse(ZidSubscription.objects.get(store_id="507530").is_active)

    def test_sweep_keeps_subscription_within_grace_or_in_future(self):
        self.event("app.market.subscription.active")
        ZidSubscription.objects.filter(store_id="507530").update(
            end_date=timezone.now() - timedelta(hours=12))
        self.assertEqual(zid_service.expire_overdue_subscriptions(), 0)
        self.merchant.refresh_from_db()
        self.assertTrue(self.merchant.is_active)

    # 3) حدث انتهاء قديم بعد تجديد
    def test_stale_expired_event_after_renew_does_not_deactivate(self):
        new_end = (timezone.now() + timedelta(days=60)).isoformat()
        old_end = (timezone.now() - timedelta(days=1)).isoformat()
        self.event("app.market.subscription.renew", end_date=new_end)
        self.event("app.market.subscription.expired", end_date=old_end)
        self.merchant.refresh_from_db()
        self.assertTrue(self.merchant.is_active)
        self.assertTrue(ZidSubscription.objects.get(store_id="507530").is_active)

    def test_expired_without_dates_still_deactivates(self):
        self.event("app.market.subscription.active")
        self.event("app.market.subscription.expired", end_date=None)
        self.merchant.refresh_from_db()
        self.assertFalse(self.merchant.is_active)

    # 4) التجربة المجانية كـ install/authorized
    def test_free_trial_install_event_activates_subscription(self):
        self.event("app.market.application.install", plan_type="Free Trial", plan_name="Starter")
        sub = ZidSubscription.objects.get(store_id="507530")
        self.assertTrue(sub.is_active)
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 100)

    def test_install_event_without_trial_is_only_logged(self):
        self.event("app.market.application.install", plan_type="Paid")
        self.assertFalse(ZidSubscription.objects.filter(store_id="507530").exists())


class ArabicPlanNameQuotaTests(SimpleTestCase):
    """أسماء باقات زد العربية (بوابة الشركاء بتفرض حروف عربية بالاسم العربي) بتحلّ لنفس الرصيد."""

    def _sub(self, name):
        from types import SimpleNamespace
        return SimpleNamespace(plan_id="", plan_name=name, store_id="s1")

    def test_arabic_and_english_names_map_to_same_quotas(self):
        from apitokens.services import zid
        for ar, en, images, chats in [
            ("مجانية", "Free", 10, 100), ("ستارتر", "Starter", 100, 1000),
            ("جروث", "Growth", 300, 3000), ("برو", "Pro", 1000, 10000),
        ]:
            self.assertEqual(zid.plan_quota(self._sub(ar)), images, ar)
            self.assertEqual(zid.plan_quota(self._sub(en)), images, en)
            self.assertEqual(zid.plan_chat_quota(self._sub(ar)), chats, ar)
