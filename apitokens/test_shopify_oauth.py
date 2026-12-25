"""تثبيت التطبيق العام: HMAC الرابط، state، تبديل الكود بتوكن منتهي، تجديد التوكن، إعادة التثبيت."""
import hashlib
import hmac
import time
from datetime import timedelta
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlencode, urlparse

from django.test import TestCase, override_settings
from django.utils import timezone

from .models import ApiToken, MerchantAccount, ShopifyConnection, ShopifySubscription
from .services import shopify as svc
from .shopify_views import CONNECTION_SESSION_KEY, SHOP_SESSION_KEY, STATE_SESSION_KEY

SECRET = "oauth-secret-for-tests"
SHOP = "peplo-test.myshopify.com"

CONFIG = dict(
    SHOPIFY_CLIENT_ID="client123", SHOPIFY_API_SECRET=SECRET, SITE_BASE_URL="https://peplo.example.com",
    SHOPIFY_SCOPES="read_products,read_orders",
)


def signed_query(params, secret=SECRET):
    params = dict(params)
    params.setdefault("timestamp", str(int(time.time())))
    message = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    params["hmac"] = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return urlencode(params)


def token_response(**extra):
    body = {
        "access_token": "shpat_new", "scope": "read_products,read_orders", "expires_in": 3600,
        "refresh_token": "shprt_new", "refresh_token_expires_in": 7776000,
    }
    body.update(extra)
    return Mock(ok=True, status_code=200, json=Mock(return_value=body))


@override_settings(**CONFIG)
class HmacTests(TestCase):
    def test_valid(self):
        self.assertTrue(svc.verify_query_hmac(signed_query({"shop": SHOP, "host": "abc"}), SECRET))

    def test_tampered_param_rejected(self):
        query = signed_query({"shop": SHOP}).replace("peplo-test", "evil")
        self.assertFalse(svc.verify_query_hmac(query, SECRET))

    def test_missing_hmac_and_empty_secret_rejected(self):
        self.assertFalse(svc.verify_query_hmac(f"shop={SHOP}&timestamp={int(time.time())}", SECRET))
        self.assertFalse(svc.verify_query_hmac(signed_query({"shop": SHOP}, secret=""), ""))

    def test_old_timestamp_rejected(self):
        old = str(int(time.time()) - 7200)
        self.assertFalse(svc.verify_query_hmac(signed_query({"shop": SHOP, "timestamp": old}), SECRET))

    def test_shop_domain_validation(self):
        for bad in ("", "evil.com", "a.myshopify.com.evil.com", "-x.myshopify.com", "x.myshopify.com/path"):
            self.assertFalse(svc.is_valid_shop_domain(bad), bad)
        self.assertTrue(svc.is_valid_shop_domain(SHOP))


@override_settings(**CONFIG)
class LaunchTests(TestCase):
    def test_unsigned_launch_rejected(self):
        self.assertEqual(self.client.get("/shopify/app/", {"shop": SHOP}).status_code, 400)

    def test_invalid_shop_rejected(self):
        self.assertEqual(self.client.get("/shopify/app/?" + signed_query({"shop": "evil.com"})).status_code, 400)

    @override_settings(SHOPIFY_API_SECRET="")
    def test_unconfigured_is_503(self):
        self.assertEqual(self.client.get("/shopify/app/?" + signed_query({"shop": SHOP})).status_code, 503)

    def test_new_shop_redirects_to_authorize_with_state(self):
        resp = self.client.get("/shopify/install/?" + signed_query({"shop": SHOP}))
        self.assertEqual(resp.status_code, 302)
        url = urlparse(resp["Location"])
        self.assertEqual(url.netloc, SHOP)
        self.assertEqual(url.path, "/admin/oauth/authorize")
        q = parse_qs(url.query)
        self.assertEqual(q["client_id"], ["client123"])
        self.assertEqual(q["redirect_uri"], ["https://peplo.example.com/shopify/callback/"])
        self.assertEqual(q["scope"], ["read_products,read_orders"])
        self.assertEqual(q["state"], [self.client.session[STATE_SESSION_KEY]])

    def test_installed_shop_goes_to_portal_without_oauth(self):
        merchant = ApiToken.objects.create(label="S", image_quota=1)
        conn = ShopifyConnection.objects.create(merchant=merchant, shop_domain=SHOP, refresh_token="r")
        resp = self.client.get("/shopify/app/?" + signed_query({"shop": SHOP}))
        self.assertRedirects(resp, "/shopify/portal/", fetch_redirect_response=False)
        self.assertEqual(self.client.session[CONNECTION_SESSION_KEY], conn.pk)

    def test_legacy_manual_connection_without_refresh_token_goes_through_oauth(self):
        merchant = ApiToken.objects.create(label="S", image_quota=1)
        ShopifyConnection.objects.create(merchant=merchant, shop_domain=SHOP, access_token="old")
        resp = self.client.get("/shopify/app/?" + signed_query({"shop": SHOP}))
        self.assertIn("/admin/oauth/authorize", resp["Location"])

    def test_portal_entry_without_session_is_400(self):
        self.assertEqual(self.client.get("/shopify/portal/").status_code, 400)


@override_settings(**CONFIG)
class CallbackTests(TestCase):
    def start(self):
        self.client.get("/shopify/app/?" + signed_query({"shop": SHOP}))
        return self.client.session[STATE_SESSION_KEY]

    def callback(self, state, **extra):
        params = {"shop": SHOP, "code": "authcode", "state": state, **extra}
        return self.client.get("/shopify/callback/?" + signed_query(params))

    @patch("apitokens.shopify_views.start_initial_sync")
    @patch("apitokens.services.shopify.get_shop_info")
    @patch("apitokens.services.shopify.requests.post")
    def test_install_creates_merchant_connection_and_expiring_tokens(self, post, info, sync):
        post.return_value = token_response()
        info.return_value = {"name": "Peplo Test", "currency": "SAR", "primary_domain": "shop.example.com"}
        resp = self.callback(self.start())
        self.assertRedirects(resp, "/shopify/setup/", fetch_redirect_response=False)
        args, kwargs = post.call_args
        self.assertEqual(args[0], f"https://{SHOP}/admin/oauth/access_token")
        self.assertEqual(kwargs["data"]["code"], "authcode")
        self.assertEqual(kwargs["data"]["expiring"], "1")
        self.assertEqual(kwargs["data"]["client_secret"], SECRET)
        conn = ShopifyConnection.objects.get(shop_domain=SHOP)
        self.assertEqual(conn.access_token, "shpat_new")
        self.assertEqual(conn.refresh_token, "shprt_new")
        self.assertEqual(conn.primary_domain, "shop.example.com")
        self.assertTrue(conn.token_expires_at > timezone.now())
        self.assertEqual(conn.merchant.label, "Peplo Test")
        self.assertEqual(conn.merchant.currency, "SAR")
        self.assertEqual((conn.merchant.image_quota, conn.merchant.chat_quota), (10, 100))
        sync.assert_called_once_with(conn.pk)

    @patch("apitokens.shopify_views.start_initial_sync")
    @patch("apitokens.services.shopify.get_shop_info")
    @patch("apitokens.services.shopify.requests.post")
    def test_install_applies_subscription_that_arrived_first(self, post, info, sync):
        post.return_value = token_response()
        info.return_value = {"name": "P", "currency": "USD", "primary_domain": ""}
        ShopifySubscription.objects.create(shop_domain=SHOP, plan_name="Growth", is_active=True)
        self.callback(self.start())
        merchant = ShopifyConnection.objects.get(shop_domain=SHOP).merchant
        self.assertEqual((merchant.image_quota, merchant.chat_quota), (300, 3000))

    @patch("apitokens.shopify_views.start_initial_sync")
    @patch("apitokens.services.shopify.get_shop_info")
    @patch("apitokens.services.shopify.requests.post")
    def test_reinstall_reactivates_but_respects_staff_suspension(self, post, info, sync):
        post.return_value = token_response()
        info.return_value = {"name": "P", "currency": "USD", "primary_domain": ""}
        merchant = ApiToken.objects.create(label="S", image_quota=1, is_active=False, suspended_by_staff=True)
        ShopifyConnection.objects.create(merchant=merchant, shop_domain=SHOP, is_active=False)
        self.callback(self.start())
        merchant.refresh_from_db()
        self.assertTrue(ShopifyConnection.objects.get(shop_domain=SHOP).is_active)
        self.assertFalse(merchant.is_active)

    @patch("apitokens.services.shopify.requests.post")
    def test_wrong_state_rejected_before_any_token_call(self, post):
        self.start()
        self.assertEqual(self.callback("forged").status_code, 400)
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_callback_without_session_state_rejected(self, post):
        self.assertEqual(self.callback("anything").status_code, 400)
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_callback_for_different_shop_than_started_rejected(self, post):
        state = self.start()
        session = self.client.session
        session[SHOP_SESSION_KEY] = "other.myshopify.com"
        session.save()
        self.assertEqual(self.callback(state).status_code, 400)
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_unsigned_callback_rejected(self, post):
        state = self.start()
        resp = self.client.get("/shopify/callback/", {"shop": SHOP, "code": "c", "state": state})
        self.assertEqual(resp.status_code, 400)
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_exchange_failure_is_502_and_creates_nothing(self, post):
        post.return_value = Mock(ok=False, status_code=400, text="bad")
        self.assertEqual(self.callback(self.start()).status_code, 502)
        self.assertFalse(ShopifyConnection.objects.exists())

    def test_portal_entry_creates_invite_for_installed_shop(self):
        merchant = ApiToken.objects.create(label="S", image_quota=1)
        conn = ShopifyConnection.objects.create(merchant=merchant, shop_domain=SHOP, refresh_token="r")
        session = self.client.session
        session[CONNECTION_SESSION_KEY] = conn.pk
        session.save()
        resp = self.client.get("/shopify/portal/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/portal/", resp["Location"])
        merchant.refresh_from_db()
        self.assertTrue(merchant.portal_key_hash)


@override_settings(**CONFIG)
class TokenRefreshTests(TestCase):
    def make(self, **kw):
        merchant = ApiToken.objects.create(label="S", image_quota=1)
        defaults = dict(
            merchant=merchant, shop_domain=SHOP, access_token="old", refresh_token="r1",
            token_expires_at=timezone.now() - timedelta(minutes=1),
        )
        defaults.update(kw)
        return ShopifyConnection.objects.create(**defaults)

    @patch("apitokens.services.shopify.requests.post")
    def test_valid_token_is_reused(self, post):
        conn = self.make(token_expires_at=timezone.now() + timedelta(minutes=30))
        self.assertEqual(svc.get_access_token(conn), "old")
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_expired_token_is_refreshed_and_new_refresh_token_saved(self, post):
        post.return_value = token_response(access_token="fresh", refresh_token="r2")
        conn = self.make()
        self.assertEqual(svc.get_access_token(conn), "fresh")
        data = post.call_args.kwargs["data"]
        self.assertEqual((data["grant_type"], data["refresh_token"]), ("refresh_token", "r1"))
        conn.refresh_from_db()
        self.assertEqual((conn.access_token, conn.refresh_token), ("fresh", "r2"))

    @patch("apitokens.services.shopify.requests.post")
    def test_token_about_to_expire_is_refreshed(self, post):
        post.return_value = token_response(access_token="fresh")
        conn = self.make(token_expires_at=timezone.now() + timedelta(minutes=2))
        self.assertEqual(svc.get_access_token(conn), "fresh")

    @patch("apitokens.services.shopify.requests.post")
    def test_other_worker_already_refreshed_is_reused(self, post):
        conn = self.make()
        ShopifyConnection.objects.filter(pk=conn.pk).update(
            access_token="by-other", refresh_token="r9", token_expires_at=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual(svc.get_access_token(conn), "by-other")
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_inactive_connection_does_not_refresh(self, post):
        conn = self.make(is_active=False)
        with self.assertRaises(svc.ShopifyError):
            svc.get_access_token(conn)
        post.assert_not_called()

    @patch("apitokens.services.shopify.requests.post")
    def test_refresh_failure_raises(self, post):
        post.return_value = Mock(ok=False, status_code=400, text="x")
        with self.assertRaises(svc.ShopifyError):
            svc.get_access_token(self.make())

    def test_manual_connection_without_refresh_token_keeps_old_behaviour(self):
        conn = self.make(refresh_token="", token_expires_at=None, access_token="static")
        self.assertEqual(svc.get_access_token(conn), "static")


class ShopifySetupPageTests(TestCase):
    def test_setup_requires_installed_session(self):
        self.assertEqual(self.client.get("/shopify/setup/").status_code, 400)

    @override_settings(SHOPIFY_CLIENT_ID="cid123")
    def test_setup_page_has_activation_link_and_dashboard_link(self):
        merchant = ApiToken.objects.create(label="S", image_quota=1)
        conn = ShopifyConnection.objects.create(merchant=merchant, shop_domain=SHOP, refresh_token="r")
        session = self.client.session
        session[CONNECTION_SESSION_KEY] = conn.pk
        session.save()
        res = self.client.get("/shopify/setup/")
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertIn(f"https://{SHOP}/admin/themes/current/editor?context=apps&amp;activateAppId=cid123/peplo_embed", html)
        self.assertIn("App embeds", html)
        self.assertIn("Online Store", html)
        self.assertIn('href="/shopify/portal/"', html)
