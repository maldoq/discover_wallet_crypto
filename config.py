import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


class Config:
    # --- Flask ---
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-prod")
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT = int(os.getenv("FLASK_PORT", "5000"))

    # --- Blockchain.info explorer-gateway-kt ---
    BLOCKCHAIN_HOST = os.getenv("BLOCKCHAIN_HOST", "api.blockchain.info")
    BLOCKCHAIN_TIMEOUT = int(os.getenv("BLOCKCHAIN_TIMEOUT", "15"))

    # --- SQLite ---
    DB_PATH = Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "explorer.db")))

    # --- Ethereum RPC (ENS, optionnel) ---
    ETH_RPC_URL = os.getenv("ETH_RPC_URL", "")

    # --- Sepolia (réseau de test) ---
    # Adresse publique affichée par défaut sur « Mon adresse ».
    SEPOLIA_ADDRESS = os.getenv("SEPOLIA_ADDRESS", "").strip()
    SEPOLIA_RPC_URLS = [
        url.strip()
        for url in os.getenv(
            "SEPOLIA_RPC_URLS",
            "https://ethereum-sepolia-rpc.publicnode.com,https://sepolia.drpc.org",
        ).split(",")
        if url.strip()
    ]
    # Tout indexeur compatible avec l'API Etherscan (module=account&action=txlist).
    SEPOLIA_INDEXER_URL = os.getenv(
        "SEPOLIA_INDEXER_URL",
        "https://api.routescan.io/v2/network/testnet/evm/11155111/etherscan/api",
    )
    SEPOLIA_TIMEOUT = int(os.getenv("SEPOLIA_TIMEOUT", "12"))

    # --- Etherscan (nametags, optionnel) ---
    ETHERSCAN_API_KEY = os.getenv("ETHERSCAN_API_KEY", "")

    # --- CoinGecko ---
    COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
    PRICE_CACHE_TTL = int(os.getenv("PRICE_CACHE_TTL", "60"))
    DEFAULT_VS_CURRENCY = os.getenv("DEFAULT_VS_CURRENCY", "usd")

    # --- Scraper ---
    SCRAPER_ENABLED = os.getenv("SCRAPER_ENABLED", "true").lower() == "true"
    SCRAPER_TIMEOUT_MS = int(os.getenv("SCRAPER_TIMEOUT_MS", "20000"))
    SCRAPER_HEADLESS = os.getenv("SCRAPER_HEADLESS", "true").lower() == "true"

    # --- Limites ---
    MAX_TX_PER_REQUEST = int(os.getenv("MAX_TX_PER_REQUEST", "20"))
    RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))