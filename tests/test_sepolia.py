"""Lancer : python -m unittest discover tests"""
import os
import re
import tempfile
import unittest

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["SCRAPER_ENABLED"] = "false"

import requests
from eth_account import Account

from app import create_app
from services.sepolia_service import SepoliaError, SepoliaService, format_eth
from services.wallet_service import address_from_key, create_wallet, to_checksum

ME = "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf"
BOB = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
EVE = "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359"


def tx(sender, to, value, error="0"):
    return {"hash": "0x" + "ab" * 32, "from": sender.lower(), "to": to.lower(),
            "value": str(value), "timeStamp": "1798591596", "isError": error}


class WalletTest(unittest.TestCase):
    def test_known_vector(self):
        self.assertEqual(address_from_key((1).to_bytes(32, "big")), ME)
        self.assertEqual(to_checksum(BOB.lower()), BOB)

    def test_wallet_matches_eth_account_and_keystore(self):
        w = create_wallet("un-mot-de-passe-long")
        self.assertEqual(Account.from_key(w["private_key"]).address, w["address"])
        self.assertEqual("0x" + Account.decrypt(w["keystore"], "un-mot-de-passe-long").hex().removeprefix("0x"),
                         w["private_key"])


class ServiceTest(unittest.TestCase):
    def test_format(self):
        for wei, text in ((0, "0"), (1, "0.000000000000000001"), (10**18, "1"),
                          (10**19, "10"), (5 * 10**16, "0.05")):
            self.assertEqual(format_eth(wei), text)

    def test_recipients(self):
        s = SepoliaService()
        s._history = lambda a: [
            tx(ME, BOB, 10**16), tx(ME, BOB, 10**16), tx(ME, EVE, 5 * 10**15),
            tx(EVE, ME, 10**18), tx(ME, EVE, 10**18, "1"), tx(ME, ME, 10**18), tx(ME, EVE, 0),
        ]
        data = s.get_recipients(ME)
        self.assertEqual([(r["address"], r["count"], r["total_eth"]) for r in data["recipients"]],
                         [(BOB, 2, "0.02"), (EVE, 1, "0.005")])
        self.assertEqual(data["total_eth"], "0.025")


class RoutesTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    def post(self, password="un-mot-de-passe-long", **kw):
        return self.client.post("/sepolia/api/portefeuille", json={"password": password}, **kw)

    def test_pages(self):
        for page in ("/", "/sepolia/", "/sepolia/mon-adresse", "/sepolia/solde",
                     "/sepolia/destinataires", "/sepolia/creer"):
            self.assertEqual(self.client.get(page).status_code, 200, page)

    def test_bad_addresses(self):
        for bad in ("0x123", BOB[:-1] + "D", "abc"):
            self.assertEqual(self.client.get(f"/sepolia/api/compte/{bad}").status_code, 400, bad)

    def test_wallet_security(self):
        from routes.sepolia import limiter
        limiter.reset()
        with self.assertNoLogs(level="INFO"):
            ok = self.post()
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.headers["Cache-Control"], "no-store")
        self.assertRegex(ok.json["address"], re.compile("^0x[0-9a-fA-F]{40}$"))
        self.assertEqual(self.client.get("/sepolia/api/portefeuille").status_code, 405)
        self.assertEqual(self.post(base_url="http://exemple.com").status_code, 403)
        self.assertEqual(self.post(base_url="https://exemple.com").status_code, 200)
        self.assertEqual(self.post("court").status_code, 400)
        self.assertEqual(self.post(None).status_code, 400)
        self.assertEqual(self.post().status_code, 429)

    def test_general_search_on_sepolia(self):
        s = self.app.extensions["services"]["sepolia"]
        s.get_account = lambda a: {"address": a, "balance_eth": "1", "nonce": 2}
        s._history = lambda a: [tx(ME, BOB, 10**16), tx(EVE, ME, 10**18), tx(ME, EVE, 10**18, "1")]
        r = self.client.get(f"/api/address/{ME}?network=sepolia")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json["chain"], r.json["tx_count"], r.json["total_sent_eth"], r.json["total_received_eth"]),
                         ("sepolia", 3, "0.01", "1"))
        self.assertNotIn("balance_usd", r.json)
        for bad in ("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", BOB[:-1] + "D"):
            self.assertEqual(self.client.get(f"/api/address/{bad}?network=sepolia").status_code, 400)

    def test_history_avoids_stale_cache_and_retries(self):
        class Http:
            calls = 0

            def get(self, url, params, timeout):
                self.params = params
                self.calls += 1
                raise requests.ConnectionError
        s = SepoliaService(Http())
        with self.assertRaises(SepoliaError):
            s._history(ME)
        self.assertIn("_", s.http.params)
        self.assertEqual(s.http.calls, 2)

    def test_history_down_keeps_balance(self):
        s = self.app.extensions["services"]["sepolia"]
        s.get_account = lambda a: {"address": a, "balance_eth": "1"}

        def down(_):
            raise SepoliaError("indisponible")
        s._history = down
        r = self.client.get(f"/sepolia/api/compte/{ME}")
        self.assertEqual((r.status_code, r.json["balance_eth"], r.json["transactions"]), (200, "1", None))
        self.assertEqual(self.client.get(f"/sepolia/api/destinataires/{ME}").status_code, 502)


if __name__ == "__main__":
    unittest.main()
