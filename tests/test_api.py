import unittest

from tests._modules import load_module

api = load_module("api")

STA = "Device.Statistics.WiFi.Radio.{r}.AccessPoint.1.AssociatedDevice.{i}.{f}"
NB = "Device.Statistics.Neighbours.{i}.{f}"


def station(radio, idx, mac, **fields):
    values = {STA.format(r=radio, i=idx, f="MACAddress"): mac}
    for key, value in fields.items():
        values[STA.format(r=radio, i=idx, f=key)] = value
    return values


def neighbour(idx, mac, ip, hostname=""):
    return {
        NB.format(i=idx, f="MACAddress"): mac,
        NB.format(i=idx, f="IPAddress"): ip,
        NB.format(i=idx, f="Hostname"): hostname,
    }


class ParseClientsTest(unittest.TestCase):
    def test_stations_on_both_bands(self):
        values = {
            **station(1, 1, "AA:BB:CC:00:00:01", Active=True, SignalStrength=52, OperatingStandard="n"),
            **station(2, 1, "aa:bb:cc:00:00:02", Active=True, SignalStrength=96, OperatingStandard="ac"),
        }
        clients = api.parse_clients(values)
        self.assertEqual(set(clients), {"aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02"})
        self.assertEqual(clients["aa:bb:cc:00:00:01"].band, "2.4 GHz")
        self.assertEqual(clients["aa:bb:cc:00:00:01"].signal_strength, 52)
        self.assertEqual(clients["aa:bb:cc:00:00:02"].band, "5 GHz")
        self.assertEqual(clients["aa:bb:cc:00:00:02"].standard, "ac")

    def test_inactive_and_empty_mac_skipped(self):
        values = {
            **station(1, 1, "aa:bb:cc:00:00:01", Active=False),
            **station(1, 2, ""),
        }
        self.assertEqual(api.parse_clients(values), {})

    def test_neighbour_prefers_ipv4(self):
        values = {
            **station(1, 1, "aa:bb:cc:00:00:01"),
            **neighbour(1, "AA:BB:CC:00:00:01", "fe80::1"),
            **neighbour(2, "aa:bb:cc:00:00:01", "192.168.0.10", "phone"),
            **neighbour(3, "aa:bb:cc:00:00:01", "fe80::2"),
        }
        client = api.parse_clients(values)["aa:bb:cc:00:00:01"]
        self.assertEqual(client.ip_address, "192.168.0.10")
        self.assertEqual(client.hostname, "phone")


class FakeClient(api.AnwebClient):
    def __init__(self, responses):
        super().__init__(None, "192.168.0.1", "admin", "pw")
        self.responses = list(responses)
        self.calls = []

    async def _post(self, path, payload):
        self.calls.append((path, payload.get("method"), self._access_token))
        return self.responses.pop(0)


LOGIN_OK = {"result": {"AccessToken": "t1", "RefreshToken": "r1"}}
LOGIN_OK_2 = {"result": {"AccessToken": "t2", "RefreshToken": "r2"}}
VALUES = {"result": {"ParameterList": [{"Name": STA.format(r=1, i=1, f="MACAddress"), "Value": "aa:bb:cc:00:00:01"}]}}
INVALID_TOKEN = {"error": {"code": 10005, "message": "Invalid Token"}}


class ClientAuthTest(unittest.IsolatedAsyncioTestCase):
    async def test_logs_in_on_first_request(self):
        client = FakeClient([LOGIN_OK, VALUES])
        clients = await client.get_wifi_clients()
        self.assertIn("aa:bb:cc:00:00:01", clients)
        self.assertEqual([c[0] for c in client.calls], ["/login?", "/cpe"])
        self.assertEqual(client.calls[1][2], "t1")

    async def test_relogin_when_token_rejected(self):
        client = FakeClient([LOGIN_OK, INVALID_TOKEN, LOGIN_OK_2, VALUES])
        await client.get_wifi_clients()
        self.assertEqual([c[0] for c in client.calls], ["/login?", "/cpe", "/login?", "/cpe"])
        self.assertEqual(client.calls[3][2], "t2")

    async def test_bad_credentials(self):
        client = FakeClient([{"error": {"code": 10001, "message": "Authentication/authorization failure"}}])
        with self.assertRaises(api.AnwebAuthError):
            await client.get_wifi_clients()

    async def test_other_rpc_error(self):
        client = FakeClient([LOGIN_OK, {"error": {"code": 9005, "message": "Invalid Parameter name"}}])
        with self.assertRaises(api.AnwebError):
            await client.get_wifi_clients()

    async def test_logout_clears_token(self):
        client = FakeClient([LOGIN_OK, VALUES, {"result": {"Status": 0}}])
        await client.get_wifi_clients()
        await client.logout()
        self.assertEqual(client.calls[-1][1], "Logout")
        self.assertIsNone(client._access_token)
