const EXPLORER = 'https://sepolia.etherscan.io';
const STORE = 'sepolia-my-address';
const result = document.getElementById('result');
const view = result.dataset.view;

/* Construit un élément sans innerHTML : aucune donnée n'est interprétée comme du HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'class') node.className = value;
    else if (typeof value === 'boolean') node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter(c => c !== null && c !== undefined));
  return node;
}

const show = (...nodes) => result.replaceChildren(...nodes.filter(Boolean));
const showError = message => show(el('p', { class: 'error', role: 'alert' }, message));
const loading = () => show(el('p', { class: 'facts' }, 'Lecture de la blockchain…'));
const external = (path, label) => el('a', { href: EXPLORER + path, target: '_blank', rel: 'noopener noreferrer', class: 'mono' }, label);
const short = hash => `${hash.slice(0, 10)}…${hash.slice(-6)}`;
const date = iso => new Date(iso).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' });
/* Virgule décimale, sans passer par un nombre flottant. */
const eth = value => `${value.replace('.', ',')} ETH`;
const plural = (n, word) => `${n} ${word}${n > 1 ? 's' : ''}`;

function readStore() { try { return localStorage.getItem(STORE); } catch { return null; } }
function writeStore(value) { try { localStorage.setItem(STORE, value); return true; } catch { return false; } }
const myAddress = () => readStore() || document.body.dataset.myAddress;

async function call(path, options) {
  let response;
  try { response = await fetch('/sepolia/api/' + path, options); }
  catch { throw new Error('Le serveur ne répond pas. Vérifiez votre connexion.'); }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new Error(data?.error || `Erreur ${response.status}. Réessayez.`);
  return data;
}

function copyButton(text, label = 'Copier') {
  return el('button', {
    type: 'button', class: 'plain small',
    onclick: async event => {
      const button = event.currentTarget;
      try { await navigator.clipboard.writeText(text); button.textContent = 'Copié'; }
      catch { button.textContent = 'Copie impossible'; }
      setTimeout(() => { button.textContent = label; }, 1800);
    },
  }, label);
}

/* ---------------- Compte : solde et transactions ---------------- */
function accountView(data) {
  const active = data.nonce > 0 || data.balance_wei !== '0' || data.transactions?.length;
  const nodes = [el('section', { class: 'panel' },
    el('p', { class: 'balance' }, eth(data.balance_eth)),
    el('div', { class: 'address-line' }, external(`/address/${data.address}`, data.address), copyButton(data.address)),
    el('p', { class: 'facts' }, active
      ? `${data.is_contract ? 'Contrat' : 'Compte'} actif sur Sepolia, ${plural(data.nonce, 'transaction')} ${data.nonce > 1 ? 'envoyées' : 'envoyée'}.`
      : "Adresse valide, mais elle n'a encore rien reçu ni envoyé sur Sepolia."))];

  nodes.push(el('h2', {}, 'Dernières transactions'));
  if (!data.transactions) nodes.push(el('p', { class: 'error' }, data.history_error));
  else if (!data.transactions.length) nodes.push(el('p', { class: 'facts' }, 'Aucune transaction pour le moment.'));
  else nodes.push(table(['Sens', 'Avec', 'Date', 'Montant'], data.transactions.map(tx => {
    const other = tx.direction === 'out' ? tx.to : tx.from;
    return [
      (tx.direction === 'out' ? 'Envoyé' : 'Reçu') + (tx.success ? '' : ' (échec)'),
      other ? external(`/address/${other}`, short(other)) : 'Création de contrat',
      external(`/tx/${tx.hash}`, date(tx.datetime)),
      eth(tx.value_eth),
    ];
  })));
  return nodes;
}

function table(headers, rows) {
  const last = headers.length - 1;
  return el('div', { class: 'table' }, el('table', {},
    el('thead', {}, el('tr', {}, ...headers.map((h, i) => el('th', { scope: 'col', class: i === last ? 'amount' : '' }, h)))),
    el('tbody', {}, ...rows.map(cells => el('tr', {}, ...cells.map((c, i) => el('td', { class: i === last ? 'amount' : '' }, c)))))));
}

async function loadAccount(address) {
  loading();
  try { show(...accountView(await call(`compte/${encodeURIComponent(address)}`))); return true; }
  catch (error) { showError(error.message); return false; }
}

const noAddress = () => show(el('section', { class: 'panel' },
  el('p', {}, "Aucune adresse n'est encore choisie."),
  el('a', { class: 'button', href: '/sepolia/creer' }, 'Créer une adresse')));

/* ---------------- Destinataires ---------------- */
async function loadRecipients(address) {
  loading();
  try {
    const data = await call(`destinataires/${encodeURIComponent(address)}`);
    const from = el('p', { class: 'facts' }, 'Depuis ', external(`/address/${address}`, address));
    if (!data.recipients.length) {
      show(from, el('p', { class: 'facts' }, "Aucun envoi d'ETH pour le moment. Un nouvel envoi peut mettre une minute à apparaître."));
      return;
    }
    show(from,
      el('p', {}, `${plural(data.recipients.length, 'adresse')}, ${eth(data.total_eth)} au total.`),
      table(['Destinataire', 'Envois', 'Total envoyé'], data.recipients.map(p => [
        external(`/address/${p.address}`, p.address),
        el('div', {}, String(p.count), el('ul', {}, ...p.transactions.slice(0, 5).map(tx =>
          el('li', {}, external(`/tx/${tx.hash}`, date(tx.datetime)))))),
        eth(p.total_eth),
      ])),
      data.truncated ? el('p', { class: 'hint' }, 'Seules les 1 000 dernières transactions sont analysées.') : null);
  } catch (error) { showError(error.message); }
}

/* ---------------- Création ---------------- */
function setupCreation() {
  const form = document.getElementById('wallet-form');
  const password = document.getElementById('password');
  const confirm = document.getElementById('confirm');
  let unsaved = false;
  addEventListener('beforeunload', event => { if (unsaved) event.preventDefault(); });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (password.value.length < 12) { showError('Le mot de passe doit contenir au moins 12 caractères.'); password.focus(); return; }
    if (password.value !== confirm.value) { showError('Les deux mots de passe sont différents.'); confirm.focus(); return; }
    const button = form.querySelector('button');
    button.disabled = true;
    show(el('p', { class: 'facts' }, 'Création et chiffrement en cours…'));
    try {
      const wallet = await call('portefeuille', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: password.value }),
      });
      form.reset();
      form.hidden = true;
      unsaved = true;
      walletView(wallet, () => { unsaved = false; });
    } catch (error) { showError(error.message); }
    finally { button.disabled = false; }
  });
}

function walletView(wallet, markSaved) {
  const hidden = '•'.repeat(24);
  const key = el('span', { class: 'mono' }, hidden);
  let visible = false;
  const toggle = el('button', {
    type: 'button', class: 'plain small', 'aria-pressed': 'false',
    onclick: () => {
      visible = !visible;
      key.textContent = visible ? wallet.private_key : hidden;
      toggle.textContent = visible ? 'Masquer' : 'Afficher';
      toggle.setAttribute('aria-pressed', String(visible));
    },
  }, 'Afficher');

  const download = el('button', {
    type: 'button',
    onclick: () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(wallet.keystore)], { type: 'application/json' }));
      el('a', { href: url, download: `keystore-${wallet.address}.json` }).click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      markSaved();
    },
  }, 'Télécharger le fichier chiffré');

  const choose = el('button', {
    type: 'button', class: 'plain',
    onclick: () => { choose.textContent = writeStore(wallet.address) ? 'Adresse enregistrée' : 'Enregistrement impossible'; },
  }, 'En faire mon adresse');

  show(el('section', { class: 'panel' },
    el('p', { class: 'warning' }, 'Sauvegardez la clé maintenant : elle disparaîtra dès que vous quitterez cette page. Ne la partagez jamais.'),
    el('dl', {},
      el('dt', {}, 'Adresse publique'),
      el('dd', { class: 'address-line' }, el('span', { class: 'mono' }, wallet.address), copyButton(wallet.address)),
      el('dt', {}, 'Clé publique'), el('dd', { class: 'mono' }, wallet.public_key),
      el('dt', {}, 'Clé privée (secrète)'),
      el('dd', { class: 'address-line' }, key, toggle, copyButton(wallet.private_key))),
    el('div', { class: 'actions' }, download, choose)),
  el('h2', {}, "Utiliser l'adresse dans MetaMask"),
  el('ol', {},
    el('li', {}, 'Dans l\'extension MetaMask, ouvrez la liste des comptes, puis « Add wallet » et « Import an account ».'),
    el('li', {}, 'Collez la clé privée, ou choisissez « JSON File » avec le fichier chiffré et son mot de passe.'),
    el('li', {}, "Vérifiez que l'adresse affichée est la même qu'ici."),
    el('li', {}, 'Dans « Networks », activez « Show test networks », puis choisissez Sepolia.')));
}

/* ---------------- Démarrage ---------------- */
const form = document.getElementById('address-form');
if (view === 'create') setupCreation();
if (view === 'recipients') myAddress() ? loadRecipients(myAddress()) : noAddress();
if (view === 'mine') myAddress() ? loadAccount(myAddress()) : noAddress();
form?.addEventListener('submit', async event => {
  event.preventDefault();
  const address = form.elements.address.value.trim();
  const ok = await loadAccount(address);
  if (ok && view === 'mine') { writeStore(address); document.getElementById('change').open = false; }
});
