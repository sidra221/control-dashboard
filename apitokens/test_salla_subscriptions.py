import json
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import ApiToken, SallaConnection, SallaSubscription
from .services import salla as salla_service

MERCHANT = "1234509876"


def iso(days):
    return (timezone.now() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


@override_settings(
    SALLA_WEBHOOK_SECRET="whsec_test",
    SALLA_PLAN_QUOTAS={"Starter": 100, "Pro": 1000, "14.99": 100},
    SALLA_PLAN_CHAT_QUOTAS={"Starter": 1000, "Pro": 10000, "14.99": 1000},
    SALLA_DEFAULT_IMAGE_QUOTA=10,
    SALLA_DEFAULT_CHAT_QUOTA=100,
)
class SallaSubscriptionTests(TestCase):
    def setUp(self):
        self.merchant = ApiToken.objects.create(label="متجر", image_quota=10, images_used=4)
        self.connection = SallaConnection.objects.create(
            merchant=self.merchant, salla_merchant_id=MERCHANT, access_token="a", refresh_token="r",
        )

    def send(self, event, secret="Bearer whsec_test", **data):
        body = {
            "event": event, "merchant": int(MERCHANT), "created_at": "2026-12-18 12:00:00",
            "data": dict({"id": 1, "subscription_id": 1510766049, "item_type": "plan",
                          "plan_type": "recurring", "plan_name": "Pro", "price": "64.99",
                          "start_date": iso(0), "end_date": iso(30)}, **data),
        }
        headers = {"HTTP_AUTHORIZATION": secret} if secret else {}
        return self.client.post("/webhooks/salla/", data=json.dumps(body),
                                content_type="application/json", **headers)

    def refresh(self):
        self.merchant.refresh_from_db()
        return self.merchant

    def test_requires_valid_secret(self):
        self.assertEqual(self.send("app.subscription.started", secret=None).status_code, 401)
        self.assertFalse(SallaSubscription.objects.exists())

    def test_started_sets_plan_quotas_and_resets_usage(self):
        self.assertEqual(self.send("app.subscription.started").status_code, 200)
        m = self.refresh()
        self.assertEqual((m.image_quota, m.chat_quota, m.images_used), (1000, 10000, 0))
        self.assertTrue(m.is_active)

    def test_null_plan_name_matches_by_price(self):
        self.send("app.subscription.started", plan_name=None, price="14.99")
        m = self.refresh()
        self.assertEqual((m.image_quota, m.chat_quota), (100, 1000))

    def test_unknown_plan_logs_warning_and_uses_default(self):
        with self.assertLogs("apitokens.services.salla", level="WARNING") as logs:
            self.send("app.subscription.started", plan_name=None, price="99.00")
        self.assertTrue(any("salla_unknown_plan" in line for line in logs.output))
        self.assertEqual(self.refresh().image_quota, 10)

    def test_addon_events_are_ignored(self):
        self.send("app.subscription.started", item_type="addon", item_slug="chat", plan_name="Pro")
        self.assertFalse(SallaSubscription.objects.exists())
        self.assertEqual(self.refresh().image_quota, 10)

    def test_expired_turns_widget_off_and_renewed_turns_it_back_on(self):
        self.send("app.subscription.started")
        self.send("app.subscription.expired", end_date=iso(30))
        self.assertFalse(self.refresh().is_active)
        self.send("app.subscription.renewed")
        self.assertTrue(self.refresh().is_active)

    def test_canceled_keeps_service_until_end_date(self):
        self.send("app.subscription.started")
        self.send("app.subscription.canceled", end_date=iso(20))
        self.assertTrue(self.refresh().is_active)
        SallaSubscription.objects.update(end_date=timezone.now() - timedelta(days=3))
        out = StringIO()
        call_command("expire_salla_subscriptions", stdout=out)
        self.assertIn("expired 1", out.getvalue())
        self.assertFalse(self.refresh().is_active)

    def test_canceled_with_past_end_date_deactivates(self):
        self.send("app.subscription.started", end_date=iso(-1))
        self.assertTrue(self.refresh().is_active)
        self.send("app.subscription.canceled", end_date=iso(-1))
        self.assertFalse(self.refresh().is_active)

    def test_stale_expired_after_renew_is_ignored(self):
        self.send("app.subscription.renewed", end_date=iso(60))
        self.send("app.subscription.expired", end_date=iso(-5))
        self.assertTrue(self.refresh().is_active)

    def test_trial_expired_after_paid_start_is_ignored(self):
        self.send("app.trial.started", plan_name="Starter", plan_type="one_time", price=None)
        self.send("app.subscription.started")
        self.send("app.trial.expired", plan_name="Starter", end_date=iso(-1))
        m = self.refresh()
        self.assertTrue(m.is_active)
        self.assertEqual(m.image_quota, 1000)

    def test_trial_started_activates_and_expired_deactivates(self):
        self.send("app.trial.started", plan_name="Starter", plan_type="one_time", end_date="2099-01-01")
        sub = SallaSubscription.objects.get(salla_merchant_id=MERCHANT)
        self.assertTrue(sub.is_active and sub.is_trial)
        self.assertEqual(self.refresh().image_quota, 100)
        self.send("app.trial.expired", plan_name="Starter", end_date="2099-01-01")
        self.assertFalse(self.refresh().is_active)

    def test_date_only_end_date_is_parsed(self):
        self.assertEqual(salla_service._parse_date("2023-07-28").hour, 23)
        self.assertIsNone(salla_service._parse_date("garbage"))
        self.assertIsNone(salla_service._parse_date(None))

    def test_sweep_ignores_future_and_grace_period(self):
        self.send("app.subscription.started")
        SallaSubscription.objects.update(end_date=timezone.now() - timedelta(hours=12))
        self.assertEqual(salla_service.expire_overdue_subscriptions(), 0)
        self.assertTrue(self.refresh().is_active)

    def test_store_without_subscription_is_unchanged(self):
        salla_service.apply_subscription(self.connection)
        m = self.refresh()
        self.assertEqual((m.image_quota, m.is_active), (10, True))

    def test_subscription_before_authorize_applies_on_install(self):
        other = "5550001111"
        body = {"event": "app.subscription.started", "merchant": int(other), "created_at": "x",
                "data": {"item_type": "plan", "plan_name": "Starter", "price": "14.99",
                         "end_date": iso(30)}}
        self.client.post("/webhooks/salla/", data=json.dumps(body), content_type="application/json",
                         HTTP_AUTHORIZATION="Bearer whsec_test")
        self.assertTrue(SallaSubscription.objects.get(salla_merchant_id=other).is_active)
        auth = {"event": "app.store.authorize", "merchant": int(other), "created_at": "x",
                "data": {"access_token": "tok", "refresh_token": "ref", "expires": 4102444800,
                         "scope": "offline_access", "token_type": "bearer"}}
        with patch("apitokens.services.salla.fill_store_info"), \
                patch("apitokens.salla_webhooks.start_initial_sync"):
            resp = self.client.post("/webhooks/salla/", data=json.dumps(auth),
                                    content_type="application/json", HTTP_AUTHORIZATION="Bearer whsec_test")
        self.assertEqual(resp.status_code, 200)
        merchant = SallaConnection.objects.get(salla_merchant_id=other).merchant
        self.assertEqual((merchant.image_quota, merchant.chat_quota), (100, 1000))
        self.assertTrue(merchant.is_active)
