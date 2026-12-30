"""
Création d'un compte Ethereum (valable sur Sepolia).

Même code que le script du TP (creer_adresse_sepolia.py). Rien n'est écrit sur le
disque, en base ou dans les journaux : la clé n'existe que le temps de la requête.
"""
import secrets

from Crypto.Hash import keccak
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eth_account import Account

# Ordre de la courbe secp256k1 : la clé privée k doit vérifier 0 < k < N.
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256


class WalletError(ValueError):
    """Erreur de saisie, affichable à l'utilisateur."""


def keccak256(data: bytes) -> bytes:
    return keccak.new(digest_bits=256, data=data).digest()


def generate_private_key() -> bytes:
    while True:
        key = secrets.token_bytes(32)
        if 0 < int.from_bytes(key, "big") < N:
            return key


def public_key(private_key: bytes) -> bytes:
    """Renvoie X || Y (64 octets, sans le préfixe 0x04)."""
    sk = ec.derive_private_key(int.from_bytes(private_key, "big"), ec.SECP256K1())
    point = sk.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    return point[1:]


def to_checksum(address: str) -> str:
    """Applique le checksum EIP-55."""
    raw = address.lower().removeprefix("0x")
    digest = keccak256(raw.encode("ascii")).hex()
    return "0x" + "".join(
        c.upper() if int(h, 16) >= 8 else c for c, h in zip(raw, digest)
    )


def address_from_key(private_key: bytes) -> str:
    return to_checksum(keccak256(public_key(private_key))[-20:].hex())


def create_wallet(password: str) -> dict:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise WalletError(
            f"Le mot de passe doit contenir au moins {MIN_PASSWORD_LENGTH} caractères."
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise WalletError("Le mot de passe est trop long.")

    key = generate_private_key()
    return {
        "address": address_from_key(key),
        "public_key": "0x" + public_key(key).hex(),
        "private_key": "0x" + key.hex(),
        # Keystore V3 (scrypt + AES-128-CTR), importable dans MetaMask.
        "keystore": Account.encrypt(key, password, kdf="scrypt"),
    }
