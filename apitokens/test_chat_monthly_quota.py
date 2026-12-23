"""رصيد المحادثات الشهري (ApiToken.chat_quota): المحادثة = جلسة ودجت، وبتنحسب لما تنبدي."""
import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import ApiToken, Conversation
from .services import llm, quota
from .services import zid as zid_service
from .test_quota_widget import HIGH_LIMITS, FakeProvider
from .widget_views import CHAT_QUOTA_REPLY, CONVERSATION_CAP_REPLY

LOGGER = "apitokens.widget_views"


@override_settings(RATE_LIMITS=HIGH_LIMITS, CHAT_MAX_MESSAGES_PER_SHOPPER_DAY=1000, CHAT_MAX_MESSAGES_PER_STORE_DAY=1000)
class ChatMonthlyQuotaTests(TestCase):
    def setUp(self):
        self.merchant = ApiToken.objects.create(label="m", token="QCHATQUOTA001", image_quota=10, chat_quota=2)
        self.client = Client()
        p = patch("apitokens.widget_views.llm.get_provider", return_value=FakeProvider(
            [llm.LLMResult(reply_text="أهلا فيك", tool_calls=[])],
        ))
        p.start()
        self.addCleanup(p.stop)
        c = patch("apitokens.widget_views.llm.chat_with_retry")
        self.mock_chat = c.start()
        self.addCleanup(c.stop)
        self.mock_chat.return_value = llm.LLMResult(reply_text="أهلا فيك", tool_calls=[])

    def chat(self, session="session-00000001", text="مرحبا", merchant=None, **extra):
        body = {"messages": [{"role": "user", "content": text}], "shopper_id": "shopper-00000001", **extra}
        if session is not None:
            body["session_id"] = session
        return self.client.post(
            "/widget/chat/", data=json.dumps(body), content_type="application/json",
            HTTP_X_API_TOKEN=(merchant or self.merchant).token,
        )

    def fill(self):
        for i in (1, 2):
            self.assertEqual(self.chat(f"session-0000000{i}").json()["reply"], "أهلا فيك")

    def test_unlimited_when_chat_quota_zero(self):
        self.merchant.chat_quota = 0
        self.merchant.save()
        for i in range(1, 6):
            self.assertEqual(self.chat(f"session-0000000{i}").json()["reply"], "أهلا فيك")
        self.assertEqual(self.chat(None).json()["reply"], "أهلا فيك")

    def test_new_conversation_blocked_when_quota_used_no_llm_call(self):
        self.fill()
        with self.assertLogs(LOGGER, level="ERROR"):
            resp = self.chat("session-00000003", "عندكم فساتين؟")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["reply"], CHAT_QUOTA_REPLY["ar"])
        self.assertEqual(self.mock_chat.call_count, 2)

    def test_english_reply(self):
        self.fill()
        with self.assertLogs(LOGGER, level="ERROR"):
            resp = self.chat("session-00000003", "Do you have dresses?")
        self.assertEqual(resp.json()["reply"], CHAT_QUOTA_REPLY["en"])

    def test_existing_conversation_continues_after_quota_used(self):
        self.fill()
        resp = self.chat("session-00000001", "وكمان شي")
        self.assertEqual(resp.json()["reply"], "أهلا فيك")
        self.assertEqual(self.mock_chat.call_count, 3)

    def test_staff_log_once_per_window(self):
        self.fill()
        with self.assertLogs(LOGGER, level="ERROR") as logs:
            self.chat("session-00000003")
            self.chat("session-00000004")
        self.assertEqual(sum("chat_monthly_quota_reached" in m for m in logs.output), 1)

    def test_missing_session_id_rejected_for_limited_store(self):
        resp = self.chat(None)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"], "session_id_required")
        self.assertEqual(self.mock_chat.call_count, 0)

    def test_quota_is_per_merchant(self):
        self.fill()
        other = ApiToken.objects.create(label="o", token="QCHATQUOTA002", image_quota=10, chat_quota=2)
        self.assertEqual(self.chat("session-00000003", merchant=other).json()["reply"], "أهلا فيك")

    @override_settings(CHAT_MAX_MESSAGES_PER_CONVERSATION=2)
    def test_single_session_message_cap(self):
        self.assertEqual(self.chat().json()["reply"], "أهلا فيك")
        self.assertEqual(self.chat().json()["reply"], "أهلا فيك")
        self.assertEqual(self.chat().json()["reply"], CONVERSATION_CAP_REPLY["ar"])
        self.assertEqual(self.mock_chat.call_count, 2)

    @override_settings(CHAT_MAX_MESSAGES_PER_CONVERSATION=1)
    def test_message_cap_not_applied_to_unlimited_store(self):
        self.merchant.chat_quota = 0
        self.merchant.save()
        for _ in range(3):
            self.assertEqual(self.chat().json()["reply"], "أهلا فيك")


class ChatStatusTests(TestCase):
    def setUp(self):
        self.merchant = ApiToken.objects.create(label="m", image_quota=10, chat_quota=3)

    def add_conversation(self, sid, started):
        c = Conversation.objects.create(merchant=self.merchant, session_id=sid)
        Conversation.objects.filter(pk=c.pk).update(started_at=started)

    def test_counts_only_conversations_in_current_window(self):
        now = timezone.now()
        self.merchant.period_start = now - timedelta(days=10)
        self.merchant.save()
        self.add_conversation("old-session-1", now - timedelta(days=11))
        self.add_conversation("new-session-1", now - timedelta(days=2))
        st = quota.chat_status(self.merchant, now)
        self.assertEqual((st["used"], st["remaining"], st["quota"]), (1, 2, 3))

    def test_window_rolls_forward_when_period_is_stale(self):
        now = timezone.now()
        self.merchant.period_start = now - timedelta(days=65)  # فترتين ونص
        self.merchant.save()
        self.assertEqual(quota.chat_window_start(self.merchant, now), self.merchant.period_start + timedelta(days=60))
        self.add_conversation("stale-session-1", now - timedelta(days=40))
        self.assertEqual(quota.chat_status(self.merchant, now)["used"], 0)

    def test_unlimited_status(self):
        self.merchant.chat_quota = 0
        st = quota.chat_status(self.merchant)
        self.assertTrue(st["unlimited"])
        self.assertIsNone(st["remaining"])


@override_settings(
    ZID_PLAN_CHAT_QUOTAS={"Free": 100, "Starter": 1000, "904": 3000}, ZID_DEFAULT_CHAT_QUOTA=100,
)
class ZidPlanChatQuotaTests(TestCase):
    def sub(self, plan_id="", plan_name=""):
        return SimpleNamespace(plan_id=plan_id, plan_name=plan_name)

    def test_by_name_and_id_and_default(self):
        self.assertEqual(zid_service.plan_chat_quota(self.sub(plan_name="Starter")), 1000)
        self.assertEqual(zid_service.plan_chat_quota(self.sub(plan_id="904", plan_name="x")), 3000)
        self.assertEqual(zid_service.plan_chat_quota(self.sub(plan_name="Unknown")), 100)

    def test_apply_subscription_sets_chat_quota_on_the_store(self):
        from .models import ZidConnection, ZidSubscription

        merchant = ApiToken.objects.create(label="z", image_quota=10, chat_quota=100)
        connection = ZidConnection.objects.create(merchant=merchant, store_id="777")
        subscription = ZidSubscription.objects.create(store_id="777", plan_name="Starter", is_active=True)
        zid_service.apply_subscription(connection, subscription, new_period=True)
        merchant.refresh_from_db()
        self.assertEqual(merchant.chat_quota, 1000)


class ShippedDefaultsTests(TestCase):
    """القيم الافتراضية بالكود = التسعير المعتمد (docs/PRICING.md). الإنتاج بيقرأ .env وممكن يتجاوزها."""

    def test_plan_tables_match_approved_pricing(self):
        from config import settings as base

        english = ("Free", "Starter", "Growth", "Pro")
        arabic = ("مجانية", "ستارتر", "جروث", "برو")  # بوابة زد تفرض حروف عربية بالاسم العربي
        self.assertEqual({k: base.ZID_PLAN_QUOTAS[k] for k in english}, {"Free": 10, "Starter": 100, "Growth": 300, "Pro": 1000})
        self.assertEqual(
            {k: base.ZID_PLAN_CHAT_QUOTAS[k] for k in english},
            {"Free": 100, "Starter": 1000, "Growth": 3000, "Pro": 10000},
        )
        for en, ar in zip(english, arabic):
            self.assertEqual(base.ZID_PLAN_QUOTAS[ar], base.ZID_PLAN_QUOTAS[en])
            self.assertEqual(base.ZID_PLAN_CHAT_QUOTAS[ar], base.ZID_PLAN_CHAT_QUOTAS[en])
