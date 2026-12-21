"""اختبارات /widget/shopify-key/ (يستهلكه app embed block بتطبيق Shopify)."""
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import ApiToken, ShopifyConnection

SHOP = "peplo-test.myshopify.com"


class ShopifyStoreKeyTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse("widget-shopify-key")
        self.merchant = ApiToken.objects.create(label="m", token="QSHOPKEY0001", image_quota=5)
        self.conn = ShopifyConnection.objects.create(merchant=self.merchant, shop_domain=SHOP)

    def get(self, shop):
        params = {} if shop is None else {"shop": shop}
        return self.client.get(self.url, params)

    def test_returns_key_for_installed_shop(self):
        r = self.get(SHOP)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True, "store_key": "QSHOPKEY0001"})
        self.assertEqual(r["Access-Control-Allow-Origin"], "*")

    def test_shop_is_case_insensitive(self):
        self.assertTrue(self.get(SHOP.upper()).json()["ok"])

    def test_unknown_shop(self):
        r = self.get("other.myshopify.com")
        self.assertEqual(r.status_code, 404)
        self.assertFalse(r.json()["ok"])

    def test_uninstalled_shop(self):
        self.conn.uninstalled_at = timezone.now()
        self.conn.is_active = False
        self.conn.save()
        r = self.get(SHOP)
        self.assertEqual(r.status_code, 404)
        self.assertFalse(r.json()["ok"])

    def test_uninstalled_at_set_even_if_active_flag_true(self):
        self.conn.uninstalled_at = timezone.now()
        self.conn.save()
        self.assertFalse(self.get(SHOP).json()["ok"])

    def test_inactive_merchant(self):
        self.merchant.is_active = False
        self.merchant.save()
        self.assertFalse(self.get(SHOP).json()["ok"])

    def test_invalid_domains_rejected(self):
        for bad in [None, "", "example.com", "evil.com/x.myshopify.com", "a.myshopify.com.evil.com",
                    "-a.myshopify.com", "a b.myshopify.com", "x" * 300 + ".myshopify.com"]:
            r = self.get(bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertFalse(r.json()["ok"])

    def test_options_preflight(self):
        self.assertEqual(self.client.options(self.url).status_code, 200)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post(self.url, {"shop": SHOP}).status_code, 405)
