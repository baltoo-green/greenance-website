/*
 * POST /api/demande-analyse (Vercel function, no dependency).
 *
 * Receives the "Recevoir l'analyse d'un site" form (analyse.js) and emails it
 * to Greenance through Azure Communication Services. "Reply" in that email
 * writes to the visitor. Nothing is stored, and no personal data is logged.
 *
 * Environment variables, set in Vercel and never in this repository:
 * - ACS_CONNEXION: connection string of the Azure resource
 *   (endpoint=https://...;accesskey=...)
 * - ACS_EXPEDITEUR: sender address of the domain linked to that resource
 *
 * Answers { "ok": true } once Azure has taken the email, { "ok": false } otherwise.
 */
'use strict';

const crypto = require('crypto');

const DESTINATAIRE = 'balthazar.courtois@greenance.fr';
const API_VERSION = '2025-09-01';
// The dialog gives up after 20 s: stay below it.
const ENVOI_MS = 8000;
const SUIVI_MS = 7000;
// Same rule as in analyse.js.
const EMAIL_RE = /^[^\s@<>(),;:"\[\]\\]+@[^\s@<>(),;:"\[\]\\]+\.[^\s@.<>(),;:"\[\]\\]{2,}$/;

const attendre = (ms) => new Promise((r) => setTimeout(r, ms));

function nettoyer(valeur, max) {
  if (typeof valeur !== 'string') return '';
  return valeur.replace(/[\u0000-\u001f\u007f\u2028\u2029]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
}

function echapper(texte) {
  return texte.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function lireConnexion(chaine) {
  const endpoint = /endpoint=([^;]+)/i.exec(chaine || '');
  const cle = /accesskey=([^;]+)/i.exec(chaine || '');
  if (!endpoint || !cle) return null;
  return { endpoint: endpoint[1].trim().replace(/\/+$/, ''), cle: cle[1].trim() };
}

// Request signed as Azure asks: HMAC-SHA256 of the method, path, date, host and body hash.
function appelSigne(methode, adresse, corps, cle, delai) {
  const url = new URL(adresse);
  const date = new Date().toUTCString();
  const empreinte = crypto.createHash('sha256').update(corps, 'utf8').digest('base64');
  const aSigner = methode + '\n' + url.pathname + url.search + '\n' + date + ';' + url.host + ';' + empreinte;
  const signature = crypto.createHmac('sha256', Buffer.from(cle, 'base64')).update(aSigner, 'utf8').digest('base64');
  const headers = {
    'x-ms-date': date,
    'x-ms-content-sha256': empreinte,
    Authorization: 'HMAC-SHA256 SignedHeaders=x-ms-date;host;x-ms-content-sha256&Signature=' + signature
  };
  if (corps) headers['Content-Type'] = 'application/json';
  return fetch(url, { method: methode, headers, body: corps || undefined, signal: AbortSignal.timeout(delai) });
}

function composer(d, expediteur) {
  const lignes = [
    ['Entreprise à analyser', d.entreprise],
    ['Prénom', d.prenom],
    ['Nom', d.nom],
    ['E-mail', d.email],
    ['Langue du site', d.langue],
    ['Page', d.page || '-'],
    ['Bouton', d.origine || '-']
  ];
  const intro = "Nouvelle demande d'analyse reçue sur greenance.fr.";
  const fin = '« Répondre » écrit directement à cette personne.';
  const tableau = lignes.map(([nom, valeur]) =>
    '<tr><td style="padding:6px 16px 6px 0;color:#6B7280;vertical-align:top">' + nom +
    '</td><td style="padding:6px 0"><strong>' + echapper(valeur) + '</strong></td></tr>').join('');
  return {
    senderAddress: expediteur,
    recipients: { to: [{ address: DESTINATAIRE }] },
    replyTo: [{ address: d.email, displayName: d.prenom + ' ' + d.nom }],
    content: {
      subject: "Demande d'analyse : " + d.entreprise + ' (' + d.prenom + ' ' + d.nom + ')',
      plainText: intro + '\n\n' + lignes.map(([nom, valeur]) => nom + ' : ' + valeur).join('\n') + '\n\n' + fin,
      html: '<p>' + intro + '</p><table style="border-collapse:collapse">' + tableau + '</table><p>' + fin + '</p>'
    },
    userEngagementTrackingDisabled: true
  };
}

async function envoyer(message, connexion) {
  const envoi = await appelSigne('POST', connexion.endpoint + '/emails:send?api-version=' + API_VERSION,
    JSON.stringify(message), connexion.cle, ENVOI_MS);
  if (envoi.status !== 202) {
    console.error('demande-analyse: Azure refused the email, status', envoi.status, envoi.headers.get('x-ms-error-code') || '');
    return false;
  }

  // Azure sends the email just after answering: follow it for a few seconds to catch a failure.
  const suivi = envoi.headers.get('operation-location');
  // The key only ever signs requests to our own Azure resource.
  if (!suivi || new URL(suivi).host !== new URL(connexion.endpoint).host) return true;
  const limite = Date.now() + SUIVI_MS;
  while (Date.now() + 1000 < limite) {
    await attendre(1000);
    let etat;
    try {
      const reponse = await appelSigne('GET', suivi, '', connexion.cle, Math.max(500, limite - Date.now()));
      etat = reponse.ok ? (await reponse.json()).status : '';
    } catch (e) {
      break;
    }
    if (etat === 'Succeeded') return true;
    if (etat === 'Failed' || etat === 'Canceled') {
      console.error('demande-analyse: Azure could not send the email, state', etat);
      return false;
    }
  }
  // Accepted by Azure, final state not known yet.
  return true;
}

module.exports = async function demandeAnalyse(req, res) {
  const repondre = (code, ok) => {
    res.setHeader('Cache-Control', 'no-store');
    res.status(code).json({ ok });
  };

  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return repondre(405, false);
  }
  // Only our own pages may send the form.
  if (req.headers.origin) {
    let hote = '';
    try { hote = new URL(req.headers.origin).host; } catch (e) { /* "null" origin */ }
    if (hote !== req.headers.host) return repondre(403, false);
  }
  if (!/^application\/json\b/i.test(req.headers['content-type'] || '')) return repondre(415, false);

  let b;
  try { b = req.body; } catch (e) { return repondre(400, false); }
  if (!b || typeof b !== 'object') return repondre(400, false);

  // Trap field filled in: a robot. It is told "ok" and nothing is sent.
  if (nettoyer(b.site_web, 200)) return repondre(200, true);

  const d = {
    entreprise: nettoyer(b.entreprise, 150),
    prenom: nettoyer(b.prenom, 80),
    nom: nettoyer(b.nom, 80),
    email: nettoyer(b.email, 200),
    origine: nettoyer(b.origine, 60),
    page: nettoyer(b.page, 120),
    langue: b.langue === 'en' ? 'anglais' : 'français'
  };
  if (!d.entreprise || !d.prenom || !d.nom || !EMAIL_RE.test(d.email)) return repondre(400, false);

  const connexion = lireConnexion(process.env.ACS_CONNEXION);
  const expediteur = (process.env.ACS_EXPEDITEUR || '').trim();
  if (!connexion || !expediteur) {
    console.error('demande-analyse: ACS_CONNEXION or ACS_EXPEDITEUR is missing');
    return repondre(500, false);
  }

  try {
    const ok = await envoyer(composer(d, expediteur), connexion);
    return repondre(ok ? 200 : 502, ok);
  } catch (e) {
    console.error('demande-analyse: sending failed,', e && e.name);
    return repondre(502, false);
  }
};
