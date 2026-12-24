import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import ApiToken, Product, WooCommerceConnection, WooConnectRequest
from .services import woocommerce as woo

SECRET = "s" * 40
SITE = "https://shop.example.com"


def post(client, name, data):
    return client.post(reverse(name), data=json.dumps(data), content_type="application/json")


@override_settings(WOO_DEFAULT_IMAGE_QUOTA=10, WOO_DEFAULT_CHAT_QUOTA=100)
class WooPluginFlowTests(TestCase):
    def setUp(self):
        patches = [
            mock.patch.object(woo, "assert_public_host"),
            mock.patch.object(woo, "get_store_info", return_value={"currency": "SAR"}),
            mock.patch.object(woo, "delete_webhooks"),
            mock.patch("apitokens.woocommerce_plugin_views.start_initial_sync"),
        ]
        self.mocks = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)
        self.sync = self.mocks[3]

    def _start(self, site=SITE, secret=SECRET):
        return post(self.client, "woo-connect-start", {"site_url": site, "secret": secret})

    def _connect(self):
        state = self._start().json()["state"]
        with self.captureOnCommitCallbacks(execute=True):
            res = post(self.client, "woo-connect-callback", {
                "user_id": state, "consumer_key": "ck_x", "consumer_secret": "cs_x", "key_id": 1,
            })
        self.assertEqual(res.status_code, 200)
        return state

    def test_start_requires_https_and_long_secret(self):
        self.assertEqual(self._start(site="http://shop.example.com").status_code, 400)
        self.assertEqual(self._start(secret="short").status_code, 400)
        self.assertEqual(WooConnectRequest.objects.count(), 0)

    def test_start_rejects_private_hosts(self):
        self.mocks[0].side_effect = woo.WooCommerceError("blocked")
        self.assertEqual(self._start().json()["error"], "host_not_allowed")

    def test_full_flow_creates_free_merchant_and_syncs(self):
        self._connect()
        conn = WooCommerceConnection.objects.get(site_url=SITE)
        self.assertTrue(conn.is_active)
        self.assertEqual(conn.merchant.image_quota, 10)
        self.assertEqual(conn.merchant.chat_quota, 100)
        self.assertEqual(conn.merchant.currency, "SAR")
        self.assertEqual(conn.consumer_key, "ck_x")
        self.assertNotEqual(conn.plugin_secret_hash, SECRET)
        self.sync.assert_called_once()
        self.assertEqual(WooConnectRequest.objects.count(), 0)

    def test_callback_without_valid_state_is_refused(self):
        res = post(self.client, "woo-connect-callback", {
            "user_id": "nope", "consumer_key": "ck", "consumer_secret": "cs"})
        self.assertEqual(res.status_code, 403)
        self.assertFalse(WooCommerceConnection.objects.exists())

    def test_state_is_single_use(self):
        state = self._connect()
        res = post(self.client, "woo-connect-callback", {
            "user_id": state, "consumer_key": "ck_y", "consumer_secret": "cs_y"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(WooCommerceConnection.objects.get(site_url=SITE).consumer_key, "ck_x")

    def test_expired_state_is_refused(self):
        state = self._start().json()["state"]
        WooConnectRequest.objects.update(created_at=timezone.now() - timedelta(hours=2))
        res = post(self.client, "woo-connect-callback", {
            "user_id": state, "consumer_key": "ck", "consumer_secret": "cs"})
        self.assertEqual(res.status_code, 403)

    def test_keys_rejected_by_store_creates_nothing(self):
        self.mocks[1].side_effect = woo.WooCommerceError("401")
        state = self._start().json()["state"]
        res = post(self.client, "woo-connect-callback", {
            "user_id": state, "consumer_key": "ck", "consumer_secret": "cs"})
        self.assertEqual(res.status_code, 502)
        self.assertFalse(WooCommerceConnection.objects.exists())
        self.assertFalse(ApiToken.objects.exists())

    def test_status_needs_the_plugin_secret(self):
        self._connect()
        ok = post(self.client, "woo-connect-status", {"site_url": SITE, "secret": SECRET}).json()
        merchant = WooCommerceConnection.objects.get(site_url=SITE).merchant
        self.assertTrue(ok["connected"])
        self.assertEqual(ok["store_key"], merchant.token)
        bad = post(self.client, "woo-connect-status", {"site_url": SITE, "secret": "x" * 40}).json()
        self.assertEqual(bad, {"ok": True, "connected": False})

    def test_reconnect_same_site_keeps_merchant(self):
        self._connect()
        first = WooCommerceConnection.objects.get(site_url=SITE).merchant_id
        self._connect()
        self.assertEqual(WooCommerceConnection.objects.count(), 1)
        self.assertEqual(WooCommerceConnection.objects.get(site_url=SITE).merchant_id, first)

    def test_disconnect_removes_connection_and_synced_products_only(self):
        self._connect()
        merchant = WooCommerceConnection.objects.get(site_url=SITE).merchant
        Product.objects.create(merchant=merchant, sku="A", title="a", price=1, external_id="1")
        Product.objects.create(merchant=merchant, sku="B", title="b", price=1, external_id="")
        res = post(self.client, "woo-connect-disconnect", {"site_url": SITE, "secret": SECRET})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(WooCommerceConnection.objects.exists())
        self.assertEqual(list(Product.objects.values_list("sku", flat=True)), ["B"])
        self.mocks[2].assert_called_once()

    def test_disconnect_with_wrong_secret_is_refused(self):
        self._connect()
        res = post(self.client, "woo-connect-disconnect", {"site_url": SITE, "secret": "x" * 40})
        self.assertEqual(res.status_code, 404)
        self.assertTrue(WooCommerceConnection.objects.exists())

    def test_staff_connection_without_plugin_secret_cannot_be_disconnected_by_plugin(self):
        merchant = ApiToken.objects.create(label="m", image_quota=0)
        WooCommerceConnection.objects.create(
            merchant=merchant, site_url=SITE, consumer_key="a", consumer_secret="b")
        res = post(self.client, "woo-connect-disconnect", {"site_url": SITE, "secret": SECRET})
        self.assertEqual(res.status_code, 404)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("woo-connect-start")).status_code, 405)

    def test_portal_link_first_time_is_an_invite_then_login(self):
        from .models import MerchantAccount
        self._connect()
        res = post(self.client, "woo-connect-portal", {"site_url": SITE, "secret": SECRET}).json()
        self.assertIn("/portal/enter/", res["url"])
        merchant = WooCommerceConnection.objects.get(site_url=SITE).merchant
        MerchantAccount.objects.create(merchant=merchant, phone="966500000000")
        res = post(self.client, "woo-connect-portal", {"site_url": SITE, "secret": SECRET}).json()
        self.assertTrue(res["url"].endswith("/portal/login/"))
        bad = post(self.client, "woo-connect-portal", {"site_url": SITE, "secret": "x" * 40})
        self.assertEqual(bad.status_code, 404)
