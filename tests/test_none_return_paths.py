import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from reolink_aio.api import Host
from reolink_aio.baichuan.baichuan import Baichuan
from reolink_aio.exceptions import ReolinkError, SubscriptionError


class TestNoneReturnPaths(unittest.IsolatedAsyncioTestCase):
    async def test_ptz_subchannel_returns_without_http_fallback(self):
        host = object.__new__(Host)
        host._stream_channels = [0]
        host.baichuan = SimpleNamespace(
            set_ptz_command=AsyncMock(), set_ptz_guard=AsyncMock(), ptz_callibrate=AsyncMock()
        )
        host.send_setting = AsyncMock()

        self.assertIsNone(await host.set_ptz_command(0, sub_channel=1, command="Stop"))
        self.assertIsNone(await host.set_ptz_guard(0, sub_channel=1))
        self.assertIsNone(await host.ptz_callibrate(0, sub_channel=1))
        host.baichuan.set_ptz_command.assert_awaited_once_with(channel=0, op="Stop", sub_channel=1)
        host.baichuan.set_ptz_guard.assert_awaited_once_with(PtzGuard={"channel": 0, "cmdStr": "setPos"}, sub_channel=1)
        host.baichuan.ptz_callibrate.assert_awaited_once_with(0, 1)
        host.send_setting.assert_not_awaited()

    async def test_subscription_retries_once_then_surfaces_error(self):
        host = object.__new__(Host)
        host._host = "127.0.0.1"
        host._port = 80
        host.get_digest = AsyncMock(return_value=dict.fromkeys(("UsernameToken", "Username", "PasswordDigest", "Nonce", "Created"), "test"))
        host.unsubscribe_all = AsyncMock()
        host.subscription_send = AsyncMock(side_effect=ReolinkError("offline"))

        with self.assertRaises(SubscriptionError):
            await host.subscribe(webhook_url="http://localhost/")

        self.assertEqual(host.subscription_send.await_count, 2)
        host.unsubscribe_all.assert_awaited_once()

    async def test_dingdong_retry_handles_matching_channel_once(self):
        baichuan = object.__new__(Baichuan)
        baichuan._host = "127.0.0.1"
        baichuan.send = AsyncMock(side_effect=["<body><channel>1</channel></body>", "<body><channel>0</channel></body>"])
        baichuan.http_api = SimpleNamespace(map_chime_json_response=Mock(), _stream_channels=[0, 1], _channels=[0, 1])

        self.assertIsNone(await baichuan.GetDingDongList(channel=0))
        self.assertEqual(baichuan.send.await_count, 2)
        baichuan.http_api.map_chime_json_response.assert_called_once()
