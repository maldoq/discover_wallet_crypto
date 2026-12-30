# Explorateur d'adresses crypto

Application Flask qui affiche le solde et les transactions d'une adresse Bitcoin, Bitcoin Cash ou Ethereum. Une partie est consacrée à **Sepolia**, le réseau de test d'Ethereum.

## Recherche

Une adresse `0x…` existe à la fois sur Ethereum et sur Sepolia. Choisissez le réseau au-dessus de la barre de recherche, ou changez-en au-dessus du résultat. API : `GET /api/address/<adresse>?network=sepolia`.

## Pages Sepolia

| Page | Adresse | Rôle |
|---|---|---|
| Mon adresse | `/sepolia/mon-adresse` | Mon adresse et le nombre d'ETH que je détiens |
| Consulter un solde | `/sepolia/solde` | Le solde et les transactions d'une adresse quelconque |
| Mes destinataires | `/sepolia/destinataires` | Les adresses à qui j'ai envoyé des ETH |
| Créer une adresse | `/sepolia/creer` | Une nouvelle adresse et sa clé privée |

## Installation

Python 3.11 ou plus récent.

```bash
python -m venv env
env\Scripts\activate          # Linux ou macOS : source env/bin/activate
pip install -r requirements.txt
copy .env.example .env        # Linux ou macOS : cp .env.example .env
python app.py
```

L'application s'ouvre sur http://127.0.0.1:5000. Le scraping des noms demande aussi `playwright install chromium`, ou `SCRAPER_ENABLED=false` pour s'en passer.

## Mise en ligne

- Commande de démarrage sous Linux : `gunicorn "app:create_app()"`
- Variable à définir : `SEPOLIA_ADDRESS`, votre adresse **publique**. Elle s'affiche pour tous les visiteurs.
- Le site doit être en HTTPS : sinon, la création d'adresse est refusée.

## Sécurité de la création d'adresse

- La clé est tirée avec `secrets`, puis envoyée une seule fois au navigateur.
- Elle n'est écrite ni en base, ni sur le disque, ni dans les journaux.
- Le fichier téléchargé est un keystore V3 chiffré par mot de passe (scrypt et AES-128-CTR).
- La création est limitée à 5 demandes par minute et par adresse IP.

La clé passe par le serveur : ces adresses sont prévues pour le réseau de test. Pour créer la vôtre, lancez de préférence l'application sur votre ordinateur. N'y déposez pas de fonds réels.

## Tests

```bash
python -m unittest discover tests
```
