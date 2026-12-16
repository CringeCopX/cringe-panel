"""Checks the real client class against the installed xai-sdk without any network call.
Skipped when xai-sdk is not installed (the other tests never need it)."""
import unittest
from unittest import mock

from cringe_panel import grok_client as gc

try:
    import xai_sdk
except ImportError:  # pragma: no cover
    xai_sdk = None

LOCAL_KEY = "local-test-placeholder"


class FakeUsage:
    prompt_tokens, completion_tokens, reasoning_tokens = 900, 450, 3000


class FakeResponse:
    content = '{"attacks": [], "apology_markers": [], "rewrite": ""}'
    usage = FakeUsage()


class FakeChat:
    def __init__(self, fail=None):
        self.messages, self.fail = [], fail

    def append(self, m):
        self.messages.append(m)

    def sample(self):
        if self.fail:
            raise self.fail
        return FakeResponse()


@unittest.skipIf(xai_sdk is None, "xai-sdk not installed")
class SdkTests(unittest.TestCase):
    def client(self):
        return gc.GrokClient(environ={"XAI_API_KEY": LOCAL_KEY})

    def test_request_uses_grok_4_7_and_does_not_store_messages(self):
        seen, chat = {}, FakeChat()

        class FakeSdkClient:
            def __init__(self, api_key=None):
                seen["key"] = api_key
                self.chat = self

            def create(self, **kw):
                seen.update(kw)
                return chat

        with mock.patch.object(xai_sdk, "Client", FakeSdkClient):
            res = self.client().panel("A draft to test.", True, True)
        self.assertEqual((seen["model"], seen["store_messages"], seen["key"]), ("grok-4.7", False, LOCAL_KEY))
        self.assertEqual(list(seen["response_format"].model_json_schema()["properties"]), ["attacks", "apology_markers", "rewrite"])
        self.assertEqual(len(chat.messages), 2)
        self.assertEqual((res.usage.input_tokens, res.usage.output_tokens), (900, 450))

    def test_errors_never_contain_the_key(self):
        class FakeSdkClient:
            def __init__(self, api_key=None):
                self.chat = self

            def create(self, **kw):
                return FakeChat(fail=RuntimeError("401 bad credentials " + LOCAL_KEY))

        with mock.patch.object(xai_sdk, "Client", FakeSdkClient):
            with self.assertRaises(gc.ClientError) as cm:
                self.client().panel("A draft to test.", False, True)
        self.assertNotIn(LOCAL_KEY, str(cm.exception))

    def test_reply_model_enforces_the_same_limits_as_our_code(self):
        c = self.client()
        sdk, system, user, BaseModel, Field = c._sdk()
        model = c._reply_model(BaseModel, Field)
        good = {"role": "lawyer", "quote": "12345678", "why": "w", "severity": 3}
        model.model_validate({"attacks": [good], "apology_markers": [], "rewrite": ""})
        for bad in ({"severity": 4}, {"role": "intern"}, {"quote": "short"}):
            with self.assertRaises(Exception):
                model.model_validate({"attacks": [{**good, **bad}], "apology_markers": [], "rewrite": ""})

    def test_real_sdk_builds_the_request_offline(self):
        c = self.client()
        sdk, system, user, BaseModel, Field = c._sdk()
        chat = sdk.Client(api_key=LOCAL_KEY).chat.create(model="grok-4.7", store_messages=False, response_format=c._reply_model(BaseModel, Field))
        self.assertFalse(chat.proto.store_messages)
        self.assertIn("attacks", chat.proto.response_format.schema)


if __name__ == "__main__":
    unittest.main()
