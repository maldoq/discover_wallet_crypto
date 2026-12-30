from flask import Blueprint, current_app, jsonify, render_template, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import Config
from services.sepolia_service import SepoliaError
from services.wallet_service import WalletError, create_wallet, to_checksum
from utils.validators import ETH_RE

bp = Blueprint("sepolia", __name__, url_prefix="/sepolia")
limiter = Limiter(get_remote_address, storage_uri="memory://")

LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]"}


def _service():
    return current_app.extensions["services"]["sepolia"]


def _clean_address(address: str) -> str:
    """Valide le format, et le checksum si la casse est mixte."""
    address = address.strip()
    if not ETH_RE.match(address):
        raise WalletError("Adresse invalide : 0x suivi de 40 caractères hexadécimaux.")
    body = address[2:]
    if body not in (body.lower(), body.upper()) and to_checksum(address) != address:
        raise WalletError("Le checksum EIP-55 est incorrect : vérifiez l'adresse copiée.")
    return to_checksum(address)


# --- Pages ---------------------------------------------------------------
@bp.get("/")
@bp.get("/mon-adresse")
def my_address_page():
    return render_template("sepolia/mon_adresse.html", my_address=Config.SEPOLIA_ADDRESS)


@bp.get("/solde")
def balance_page():
    return render_template("sepolia/solde.html", my_address=Config.SEPOLIA_ADDRESS)


@bp.get("/destinataires")
def recipients_page():
    return render_template("sepolia/destinataires.html", my_address=Config.SEPOLIA_ADDRESS)


@bp.get("/creer")
def create_page():
    return render_template("sepolia/creer.html", my_address=Config.SEPOLIA_ADDRESS)


# --- API -----------------------------------------------------------------
@bp.get("/api/compte/<address>")
def account(address: str):
    address = _clean_address(address)
    data = _service().get_account(address)
    try:
        data["transactions"] = _service().get_transactions(address)
    except SepoliaError as exc:
        # Le solde reste utile même si l'indexeur est en panne.
        data["transactions"] = None
        data["history_error"] = str(exc)
    return jsonify(data)


@bp.get("/api/destinataires/<address>")
def recipients(address: str):
    return jsonify(_service().get_recipients(_clean_address(address)))


@bp.post("/api/portefeuille")
@limiter.limit("5 per minute")
def new_wallet():
    # La réponse contient la clé privée : jamais en HTTP simple hors de sa machine.
    scheme = request.headers.get("X-Forwarded-Proto", request.scheme).split(",")[0].strip()
    if scheme != "https" and request.host.rsplit(":", 1)[0] not in LOCAL_HOSTS:
        return jsonify({"error": "La création d'une clé exige une connexion HTTPS."}), 403

    body = request.get_json(silent=True)
    password = body.get("password") if isinstance(body, dict) else None
    return jsonify(create_wallet(password))


# --- Erreurs et en-têtes ---------------------------------------------------
@bp.errorhandler(WalletError)
def bad_input(exc):
    return jsonify({"error": str(exc)}), 400


@bp.errorhandler(SepoliaError)
def source_down(exc):
    return jsonify({"error": str(exc)}), 502


@bp.errorhandler(429)
def too_many(_exc):
    return jsonify({"error": "Trop de demandes. Attendez une minute."}), 429


@bp.after_request
def security_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    return response
