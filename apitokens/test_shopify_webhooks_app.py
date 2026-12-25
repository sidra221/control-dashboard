"""webhooks التطبيق العام: خصوصية إلزامية (HMAC، 401)، uninstall، اشتراكات، وتنظيف البيانات."""
import base64
import hashlib
import hmac
import json
from decimal import Decimal

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import (
    ApiToken, Conversation, Product, ShopifyConnection, ShopifySubscription, TryOnEvent, ZidConnection,
)

SECRET = "app-secret-for-tests"
SHOP = "peplo-test.myshopify.com"
URL = "/webhooks/shopify/app/"


def sign(body, secret=SECRET):
    return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


@override_settings(SHOPIFY_API_SECRET=SECRET)
class AppWebhookBase(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()
        self.merchant = ApiToken.objects.create(label="Shop", image_quota=10, chat_quota=100)
        self.connection = ShopifyConnection.objects.create(
            merchant=self.merchant, shop_domain=SHOP, access_token="t", refresh_token="r",
        )

    def post(self, topic, payload, secret=SECRET, shop=SHOP, webhook_id=None, signature=None):
        body = json.dumps(payload).encode()
        headers = {
            "HTTP_X_SHOPIFY_HMAC_SHA256": signature if signature is not None else sign(body, secret),
            "HTTP_X_SHOPIFY_TOPIC": topic,
            "HTTP_X_SHOPIFY_SHOP_DOMAIN": shop,
        }
        if webhook_id:
            headers["HTTP_X_SHOPIFY_WEBHOOK_ID"] = webhook_id
        return self.client.post(URL, data=body, content_type="application/json", **headers)


class HmacTests(AppWebhookBase):
    def test_compliance_topics_reject_bad_hmac_with_401(self):
        for topic in ("customers/data_request", "customers/redact", "shop/redact"):
            resp = self.post(topic, {"shop_domain": SHOP}, secret="wrong")
            self.assertEqual(resp.status_code, 401, topic)

    def test_missing_hmac_is_401(self):
        self.assertEqual(self.post("shop/redact", {}, signature="").status_code, 401)

    def test_non_ascii_hmac_is_401_not_500(self):
        self.assertEqual(self.post("shop/redact", {}, signature="مرحبا").status_code, 401)

    def test_valid_hmac_is_200(self):
        self.assertEqual(self.post("customers/data_request", {"shop_domain": SHOP}).status_code, 200)

    @override_settings(SHOPIFY_API_SECRET="")
    def test_unconfigured_secret_is_503_even_with_empty_key_signature(self):
        body = b"{}"
        resp = self.client.post(
            URL, data=body, content_type="application/json",
            HTTP_X_SHOPIFY_HMAC_SHA256=sign(body, ""), HTTP_X_SHOPIFY_TOPIC="shop/redact",
            HTTP_X_SHOPIFY_SHOP_DOMAIN=SHOP,
        )
        self.assertEqual(resp.status_code, 503)

    def test_invalid_shop_domain_is_400(self):
        self.assertEqual(self.post("shop/redact", {}, shop="evil.example.com").status_code, 400)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(URL).status_code, 405)

    def test_route_not_swallowed_by_token_route(self):
        self.assertEqual(reverse("shopify-app-webhook"), URL)

    def test_duplicate_delivery_is_processed_once(self):
        payload = {"app_subscription": {"admin_graphql_api_id": "gid://1", "name": "Starter", "status": "ACTIVE"}}
        self.post("app_subscriptions/update", payload, webhook_id="w1")
        ShopifySubscription.objects.update(plan_name="Changed")
        self.post("app_subscriptions/update", payload, webhook_id="w1")
        self.assertEqual(ShopifySubscription.objects.get().plan_name, "Changed")


class UninstallTests(AppWebhookBase):
    def test_uninstall_deactivates_and_clears_tokens(self):
        self.assertEqual(self.post("app/uninstalled", {}).status_code, 200)
        self.connection.refresh_from_db()
        self.merchant.refresh_from_db()
        self.assertFalse(self.connection.is_active)
        self.assertEqual(self.connection.access_token, "")
        self.assertEqual(self.connection.refresh_token, "")
        self.assertIsNotNone(self.connection.uninstalled_at)
        self.assertFalse(self.merchant.is_active)

    def test_uninstall_unknown_shop_is_200(self):
        self.assertEqual(self.post("app/uninstalled", {}, shop="other.myshopify.com").status_code, 200)

    def test_unknown_topic_is_200(self):
        self.assertEqual(self.post("app/scopes_update", {}).status_code, 200)


def sub_payload(name="Starter", status="ACTIVE", sub_id="gid://shopify/AppSubscription/1"):
    return {"app_subscription": {"admin_graphql_api_id": sub_id, "name": name, "status": status}}


class SubscriptionTests(AppWebhookBase):
    def test_active_plan_sets_quotas_and_resets_period(self):
        self.merchant.images_used = 7
        self.merchant.save()
        self.post("app_subscriptions/update", sub_payload("Growth"))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 300)
        self.assertEqual(self.merchant.chat_quota, 3000)
        self.assertEqual(self.merchant.images_used, 0)
        self.assertTrue(self.merchant.is_active)

    def test_same_event_again_does_not_reset_usage(self):
        self.post("app_subscriptions/update", sub_payload("Starter"))
        self.merchant.refresh_from_db()
        self.merchant.images_used = 5
        self.merchant.save()
        self.post("app_subscriptions/update", sub_payload("Starter"))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.images_used, 5)

    def test_cancelled_falls_back_to_free_without_deactivating(self):
        self.post("app_subscriptions/update", sub_payload("Pro"))
        self.post("app_subscriptions/update", sub_payload("Pro", "CANCELLED"))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 10)
        self.assertEqual(self.merchant.chat_quota, 100)
        self.assertTrue(self.merchant.is_active)
        self.assertFalse(ShopifySubscription.objects.get().is_active)

    def test_late_cancel_of_old_subscription_after_upgrade_is_ignored(self):
        self.post("app_subscriptions/update", sub_payload("Starter", sub_id="gid://old"))
        self.post("app_subscriptions/update", sub_payload("Pro", sub_id="gid://new"))
        self.post("app_subscriptions/update", sub_payload("Starter", "CANCELLED", sub_id="gid://old"))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 1000)
        self.assertTrue(ShopifySubscription.objects.get().is_active)

    def test_pending_does_not_change_quota(self):
        self.post("app_subscriptions/update", sub_payload("Pro", "PENDING"))
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 10)

    def test_subscription_before_install_is_applied_on_install(self):
        ShopifyConnection.objects.all().delete()
        self.post("app_subscriptions/update", sub_payload("Growth"))
        self.assertTrue(ShopifySubscription.objects.filter(shop_domain=SHOP, is_active=True).exists())

    def test_staff_suspended_merchant_stays_inactive(self):
        self.merchant.suspended_by_staff = True
        self.merchant.is_active = False
        self.merchant.save()
        self.post("app_subscriptions/update", sub_payload("Growth"))
        self.merchant.refresh_from_db()
        self.assertFalse(self.merchant.is_active)

    def test_manual_connection_without_subscription_is_untouched(self):
        self.merchant.image_quota = 55
        self.merchant.save()
        from .services import shopify as svc
        svc.apply_subscription(self.connection)
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.image_quota, 55)


class PrivacyTests(AppWebhookBase):
    def setUp(self):
        super().setUp()
        self.conv = Conversation.objects.create(
            merchant=self.merchant, session_id="s1", messages=[{"role": "user", "content": "my name is Sara"}],
            recommended_skus=["A"], acted_skus=["A"], discount_code="X10", order_id="5001",
            order_total=Decimal("20.00"),
        )
        self.other = Conversation.objects.create(
            merchant=self.merchant, session_id="s2", messages=[{"role": "user", "content": "hi"}], order_id="5002",
        )
        TryOnEvent.objects.create(merchant=self.merchant, session_id="s1", shopper_id="sh1", ip_hash="ip1", sku="A")
        TryOnEvent.objects.create(merchant=self.merchant, session_id="s2", shopper_id="sh2", ip_hash="ip2", sku="A")

    def test_data_request_returns_200_and_changes_nothing(self):
        payload = {"shop_domain": SHOP, "orders_requested": [5001], "customer": {"id": 1}, "data_request": {"id": 9}}
        with self.assertLogs("apitokens.services.shopify", "WARNING") as logs:
            self.assertEqual(self.post("customers/data_request", payload).status_code, 200)
        self.assertIn("conversations=1", logs.output[0])
        self.conv.refresh_from_db()
        self.assertTrue(self.conv.messages)

    def test_customer_redact_clears_only_that_customers_conversations(self):
        payload = {"shop_domain": SHOP, "customer": {"id": 1}, "orders_to_redact": [5001]}
        self.assertEqual(self.post("customers/redact", payload).status_code, 200)
        self.conv.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.conv.messages, [])
        self.assertEqual(self.conv.recommended_skus, [])
        self.assertEqual(self.conv.discount_code, "")
        self.assertEqual(self.conv.order_total, Decimal("20.00"))
        self.assertTrue(self.other.messages)
        mine = TryOnEvent.objects.get(session_id="s1")
        self.assertEqual((mine.shopper_id, mine.ip_hash), ("", ""))
        self.assertEqual(TryOnEvent.objects.get(session_id="s2").shopper_id, "sh2")

    def test_customer_redact_without_orders_is_noop_200(self):
        self.assertEqual(self.post("customers/redact", {"shop_domain": SHOP, "customer": {}}).status_code, 200)
        self.conv.refresh_from_db()
        self.assertTrue(self.conv.messages)

    def test_customer_redact_cannot_touch_other_shops(self):
        m2 = ApiToken.objects.create(label="Other", image_quota=1)
        ShopifyConnection.objects.create(merchant=m2, shop_domain="other.myshopify.com")
        Conversation.objects.create(merchant=m2, session_id="s9", messages=[{"a": 1}], order_id="5001")
        self.post("customers/redact", {"shop_domain": SHOP, "orders_to_redact": [5001]})
        self.assertTrue(Conversation.objects.get(session_id="s9").messages)

    def test_shop_redact_after_uninstall_deletes_everything(self):
        Product.objects.create(merchant=self.merchant, sku="A", title="T", price=Decimal("5"), external_id="1")
        ShopifySubscription.objects.create(shop_domain=SHOP, plan_name="Pro", is_active=True)
        self.post("app/uninstalled", {})
        self.assertEqual(self.post("shop/redact", {"shop_id": 1, "shop_domain": SHOP}).status_code, 200)
        self.assertFalse(ApiToken.objects.filter(pk=self.merchant.pk).exists())
        self.assertFalse(ShopifyConnection.objects.filter(shop_domain=SHOP).exists())
        self.assertFalse(Conversation.objects.exists())
        self.assertFalse(TryOnEvent.objects.exists())
        self.assertFalse(Product.objects.exists())
        self.assertFalse(ShopifySubscription.objects.exists())

    def test_shop_redact_skipped_if_shop_reinstalled(self):
        self.assertEqual(self.post("shop/redact", {"shop_domain": SHOP}).status_code, 200)
        self.assertTrue(ApiToken.objects.filter(pk=self.merchant.pk).exists())
        self.assertTrue(Conversation.objects.exists())

    def test_shop_redact_keeps_merchant_with_other_platform(self):
        ZidConnection.objects.create(merchant=self.merchant, store_id="1")
        self.post("app/uninstalled", {})
        self.post("shop/redact", {"shop_domain": SHOP})
        self.assertTrue(ApiToken.objects.filter(pk=self.merchant.pk).exists())
        self.assertFalse(ShopifyConnection.objects.filter(shop_domain=SHOP).exists())

    def test_shop_redact_unknown_shop_is_200(self):
        self.assertEqual(self.post("shop/redact", {"shop_domain": "x.myshopify.com"}, shop="x.myshopify.com").status_code, 200)


class NoTrailingSlashTests(AppWebhookBase):
    def test_url_without_trailing_slash_is_served_not_redirected(self):
        body = json.dumps({"shop_domain": SHOP}).encode()
        resp = self.client.post(
            "/webhooks/shopify/app", data=body, content_type="application/json",
            HTTP_X_SHOPIFY_HMAC_SHA256=sign(body), HTTP_X_SHOPIFY_TOPIC="app/uninstalled",
            HTTP_X_SHOPIFY_SHOP_DOMAIN=SHOP,
        )
        self.assertEqual(resp.status_code, 200)
        self.connection.refresh_from_db()
        self.assertFalse(self.connection.is_active)
