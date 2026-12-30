"""Lecture du réseau de test Sepolia : soldes, transactions, destinataires."""
import time
from datetime import datetime, timezone
from decimal import Decimal

import requests

from config import Config
from services.wallet_service import to_checksum


class SepoliaError(Exception):
    """Source Sepolia indisponible."""


def format_eth(wei: int) -> str:
    """Convertit des wei en ETH sans perte (un float arrondirait)."""
    text = f"{Decimal(wei).scaleb(-18):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


class SepoliaService:
    CHAIN_ID = 11155111
    MAX_TX = 1000
    CACHE_SECONDS = 15

    def __init__(self, session=None):
        self.http = session or requests.Session()

    # --- RPC : état du compte -------------------------------------------
    def _rpc(self, calls: list[tuple[str, list]]) -> list:
        """Essaie chaque nœud RPC jusqu'à obtenir une réponse complète."""
        body = [
            {"jsonrpc": "2.0", "id": i, "method": m, "params": p}
            for i, (m, p) in enumerate(calls)
        ]
        for url in Config.SEPOLIA_RPC_URLS:
            try:
                r = self.http.post(url, json=body, timeout=Config.SEPOLIA_TIMEOUT)
                r.raise_for_status()
                by_id = {item["id"]: item["result"] for item in r.json()}
                return [by_id[i] for i in range(len(calls))]
            except (requests.RequestException, ValueError, KeyError, TypeError):
                continue
        raise SepoliaError("Aucun nœud Sepolia ne répond. Réessayez dans un instant.")

    def get_account(self, address: str) -> dict:
        chain, balance, nonce, code = self._rpc([
            ("eth_chainId", []),
            ("eth_getBalance", [address, "latest"]),
            ("eth_getTransactionCount", [address, "latest"]),
            ("eth_getCode", [address, "latest"]),
        ])
        if int(chain, 16) != self.CHAIN_ID:
            raise SepoliaError("Le nœud interrogé n'est pas sur le réseau Sepolia.")
        wei = int(balance, 16)
        return {
            "address": to_checksum(address),
            "balance_wei": str(wei),
            "balance_eth": format_eth(wei),
            "nonce": int(nonce, 16),
            "is_contract": code not in ("0x", "0x0") and not code.startswith("0xef0100"),
        }

    # --- Indexeur : historique ------------------------------------------
    def _history(self, address: str) -> list[dict]:
        """Historique récent, avec un second essai si l'indexeur échoue."""
        try:
            return self._fetch_history(address)
        except SepoliaError:
            time.sleep(0.5)
            return self._fetch_history(address)

    def _fetch_history(self, address: str) -> list[dict]:
        try:
            r = self.http.get(
                Config.SEPOLIA_INDEXER_URL,
                params={
                    "module": "account", "action": "txlist", "address": address,
                    "page": 1, "offset": self.MAX_TX, "sort": "desc",
                    # Le cache de l'indexeur peut garder une vieille réponse plus de
                    # 20 min : ce paramètre en demande une nouvelle toutes les 15 s.
                    "_": int(time.time() // self.CACHE_SECONDS),
                },
                timeout=Config.SEPOLIA_TIMEOUT,
            )
            r.raise_for_status()
            rows = r.json().get("result")
        except (requests.RequestException, ValueError, AttributeError) as exc:
            raise SepoliaError("L'historique Sepolia est indisponible pour le moment.") from exc
        if not isinstance(rows, list):
            raise SepoliaError("L'historique Sepolia est indisponible pour le moment.")
        return rows

    @staticmethod
    def _normalize(tx: dict, address: str) -> dict:
        return {
            "hash": tx["hash"],
            "from": to_checksum(tx["from"]),
            "to": to_checksum(tx["to"]) if tx.get("to") else None,
            "value_wei": int(tx["value"]),
            "value_eth": format_eth(int(tx["value"])),
            "datetime": datetime.fromtimestamp(
                int(tx["timeStamp"]), tz=timezone.utc
            ).isoformat(),
            "success": tx.get("isError", "0") == "0",
            "direction": "out" if tx["from"].lower() == address.lower() else "in",
        }

    def get_transactions(self, address: str, limit: int = 20) -> list[dict]:
        rows = self._history(address)[:limit]
        return [self._normalize(tx, address) for tx in rows]

    def get_overview(self, address: str, limit: int = 20) -> dict:
        """Compte au format de la recherche générale (accueil)."""
        data = {**self.get_account(address), "chain": "sepolia"}
        try:
            rows = self._history(address)
        except SepoliaError as exc:
            # Le solde reste utile même si l'indexeur est en panne.
            return {**data, "transactions": [], "history_error": str(exc)}
        txs = [self._normalize(row, address) for row in rows]
        me = address.lower()

        def total(side: str) -> str:
            return format_eth(sum(
                tx["value_wei"] for tx in txs
                if tx["success"] and (tx[side] or "").lower() == me
            ))

        return {
            **data,
            "transactions": txs[:limit],
            "tx_count": len(txs),
            "total_received_eth": total("to"),
            "total_sent_eth": total("from"),
            "truncated": len(rows) >= self.MAX_TX,
        }

    def get_recipients(self, address: str) -> dict:
        """Regroupe par destinataire les envois d'ETH réussis."""
        rows = self._history(address)
        people: dict[str, dict] = {}
        for tx in (self._normalize(row, address) for row in rows):
            sent = tx["direction"] == "out" and tx["success"] and tx["value_wei"] > 0
            if not sent or not tx["to"] or tx["to"].lower() == address.lower():
                continue
            entry = people.setdefault(tx["to"], {
                "address": tx["to"], "count": 0, "wei": 0, "transactions": [],
            })
            entry["count"] += 1
            entry["wei"] += tx["value_wei"]
            entry["transactions"].append(
                {k: tx[k] for k in ("hash", "value_eth", "datetime")}
            )
        recipients = list(people.values())
        total = sum(p["wei"] for p in recipients)
        for p in recipients:
            p["total_eth"] = format_eth(p.pop("wei"))
        return {
            "recipients": recipients,
            "total_eth": format_eth(total),
            "truncated": len(rows) >= self.MAX_TX,
        }
