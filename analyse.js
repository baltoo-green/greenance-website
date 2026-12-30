/*
 * "Recevoir l'analyse d'un site" form, shown in a dialog.
 *
 * - Any element with [data-analyse] opens the dialog. Its value says where the
 *   request comes from (accueil-haut, accueil-demo, barometre-...), so the email
 *   received by Greenance shows it. The element keeps its mailto: link, which
 *   still works when JavaScript is off.
 * - The form is sent to ENDPOINT, on our own domain: api/demande-analyse.js, which
 *   emails the request to Greenance. The visitor sees "sent" only when it answers
 *   { "ok": true }, that is once the mail service has taken the email; otherwise
 *   the dialog keeps the answers and gives our address.
 * - "site_web" is a trap field, hidden from people: robots fill it in, and the
 *   function then drops the request.
 * - Nothing is stored in the browser and no cookie is set.
 */
(function () {
  'use strict';

  var ENDPOINT = '/api/demande-analyse';
  var EMAIL = 'balthazar.courtois@greenance.fr';
  var TIMEOUT_MS = 20000;
  var EMAIL_RE = /^[^\s@<>(),;:"\[\]\\]+@[^\s@<>(),;:"\[\]\\]+\.[^\s@.<>(),;:"\[\]\\]{2,}$/;

  var FIELDS = [
    { name: 'entreprise', max: 150, auto: 'off', type: 'text' },
    { name: 'prenom', max: 80, auto: 'given-name', type: 'text' },
    { name: 'nom', max: 80, auto: 'family-name', type: 'text' },
    { name: 'email', max: 200, auto: 'email', type: 'email' }
  ];

  var TEXT = {
    fr: {
      title: 'Recevoir l’analyse d’un site',
      body: 'Indiquez l’entreprise qui vous intéresse. Nous vous répondons par e-mail.',
      entreprise: 'Entreprise à analyser',
      entrepriseHint: 'Ajoutez la ville du site si vous la connaissez.',
      prenom: 'Prénom',
      nom: 'Nom',
      email: 'Adresse e-mail',
      send: 'Envoyer',
      sending: 'Envoi en cours…',
      close: 'Fermer',
      required: 'Ce champ est à remplir.',
      badEmail: 'Cette adresse e-mail semble incomplète.',
      privacy: 'Vos données servent à traiter votre demande et à en assurer le suivi.',
      privacyLink: 'Politique de confidentialité',
      privacyHref: 'politique-confidentialite.html',
      okTitle: 'Votre demande est envoyée',
      okBody: 'Merci. Nous revenons vers vous par e-mail à l’adresse indiquée.',
      fail: 'L’envoi n’a pas abouti. Réessayez dans un instant, ou écrivez-nous à '
    },
    en: {
      title: 'Get the analysis of a site',
      body: 'Tell us which company you are interested in. We will reply by email.',
      entreprise: 'Company to analyse',
      entrepriseHint: 'Add the town of the site if you know it.',
      prenom: 'First name',
      nom: 'Last name',
      email: 'Email address',
      send: 'Send',
      sending: 'Sending…',
      close: 'Close',
      required: 'Please fill in this field.',
      badEmail: 'This email address looks incomplete.',
      privacy: 'Your data is used to handle your request and follow up on it.',
      privacyLink: 'Privacy policy',
      privacyHref: 'politique-confidentialite.html?lang=en',
      okTitle: 'Your request has been sent',
      okBody: 'Thank you. We will get back to you at the email address you gave.',
      fail: 'Your request could not be sent. Please try again in a moment, or write to us at '
    }
  };

  var box = null, returnFocus = null, source = '', sending = false, openLang = 'fr', overflowBefore = '';

  function lang() {
    var l = document.documentElement.lang;
    if (l === 'en' || l === 'fr') return l;
    return window.__gnLang ? window.__gnLang('fr') : 'fr';
  }

  function css() {
    if (document.getElementById('ga-style')) return;
    var st = document.createElement('style');
    st.id = 'ga-style';
    st.textContent = [
      '#ga-box{position:fixed;inset:0;z-index:2147483002;display:flex;padding:16px;overflow-y:auto;background:rgba(18,21,18,0.45);}',
      '#ga-box *{box-sizing:border-box;}',
      '#ga-box .ga-card{position:relative;margin:auto;width:100%;max-width:500px;background:#fff;color:#1A1A1A;border-radius:22px;box-shadow:0 24px 60px rgba(0,0,0,0.25);padding:28px 28px 24px;font-family:Inter,system-ui,-apple-system,sans-serif;font-size:14.5px;line-height:1.55;text-align:left;}',
      '#ga-box h2{font-family:"Plus Jakarta Sans",Inter,system-ui,sans-serif;font-weight:800;font-size:22px;line-height:1.25;letter-spacing:-0.015em;margin:0 0 8px;color:#121512;padding-right:36px;outline:none;}',
      '#ga-box p{margin:0;color:#4B5563;}',
      '#ga-box form{margin:20px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:16px 14px;}',
      '#ga-box .ga-f{min-width:0;}',
      '#ga-box .ga-wide{grid-column:1/-1;}',
      '#ga-box label{display:block;font-weight:600;font-size:14px;color:#121512;margin:0 0 6px;}',
      '#ga-box input{display:block;width:100%;font:inherit;font-size:16px;line-height:1.4;color:#121512;background:#fff;border:1.5px solid #8A948D;border-radius:12px;padding:11px 14px;margin:0;}',
      '#ga-box input:focus{outline:2px solid #5A9E6F;outline-offset:1px;border-color:#41805A;}',
      '#ga-box input[aria-invalid="true"]{border-color:#B42318;}',
      '#ga-box .ga-hint{font-size:13px;color:#6B7280;margin-top:5px;}',
      '#ga-box .ga-err{font-size:13px;font-weight:600;color:#B42318;margin-top:5px;}',
      '#ga-box .ga-err:empty{display:none;}',
      '#ga-box .ga-trap{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden;}',
      '#ga-box .ga-btn{appearance:none;border:0;cursor:pointer;width:100%;font-family:"Plus Jakarta Sans",Inter,system-ui,sans-serif;font-weight:700;font-size:16px;line-height:1.3;padding:15px 20px;border-radius:100px;background:#41805A;color:#fff;}',
      '#ga-box .ga-btn:hover{background:#2F6B45;}',
      '#ga-box .ga-btn[aria-disabled="true"]{background:#6B7F72;cursor:default;}',
      '#ga-box .ga-fail{font-size:14px;color:#8A1C12;background:#FDF1EF;border-radius:12px;padding:12px 14px;}',
      '#ga-box .ga-fail:empty{display:none;}',
      '#ga-box .ga-note{font-size:13px;color:#6B7280;}',
      '#ga-box a{color:#2F6B45;font-weight:600;text-decoration:underline;}',
      '#ga-box .ga-x{position:absolute;top:16px;right:16px;width:36px;height:36px;border-radius:50%;border:0;background:#F4F6F4;color:#4B5563;font-size:20px;line-height:36px;cursor:pointer;padding:0;}',
      '#ga-box .ga-btn:focus-visible,#ga-box .ga-x:focus-visible,#ga-box a:focus-visible{outline:2px solid #121512;outline-offset:2px;}',
      '#ga-box .ga-ok{width:48px;height:48px;border-radius:50%;background:#EAF4EC;color:#2F6B45;display:flex;align-items:center;justify-content:center;margin:0 0 16px;}',
      '#ga-box .ga-done .ga-btn{margin-top:22px;}',
      '@media(max-width:480px){#ga-box{padding:10px;}#ga-box .ga-card{padding:22px 18px 20px;}#ga-box form{grid-template-columns:1fr;}}'
    ].join('');
    document.head.appendChild(st);
  }

  function fieldHtml(t, f) {
    var wide = f.name === 'entreprise' || f.name === 'email';
    var hint = t[f.name + 'Hint'];
    return '<div class="ga-f' + (wide ? ' ga-wide' : '') + '">' +
      '<label for="ga-' + f.name + '">' + t[f.name] + '</label>' +
      '<input id="ga-' + f.name + '" name="' + f.name + '" type="' + f.type + '" maxlength="' + f.max + '" autocomplete="' + f.auto + '"' +
      (f.type === 'email' ? ' inputmode="email" autocapitalize="off" spellcheck="false"' : '') +
      ' required aria-describedby="' + (hint ? 'ga-' + f.name + '-hint ' : '') + 'ga-' + f.name + '-err">' +
      (hint ? '<p class="ga-hint" id="ga-' + f.name + '-hint">' + hint + '</p>' : '') +
      '<p class="ga-err" id="ga-' + f.name + '-err"></p></div>';
  }

  function open(trigger) {
    if (!document.body || box) return;
    css();
    returnFocus = trigger || null;
    source = (trigger && trigger.getAttribute('data-analyse')) || '';
    openLang = lang();
    var t = TEXT[openLang];
    box = document.createElement('div');
    box.id = 'ga-box';
    // ph-no-capture: PostHog must not record anything inside this dialog.
    box.className = 'ph-no-capture';
    box.innerHTML = '<div class="ga-card" role="dialog" aria-modal="true" aria-labelledby="ga-title">' +
      '<button type="button" class="ga-x" data-ga="close" aria-label="' + t.close + '">×</button>' +
      '<h2 id="ga-title" tabindex="-1">' + t.title + '</h2>' +
      '<p>' + t.body + '</p>' +
      '<form id="ga-form" novalidate>' +
        FIELDS.map(function (f) { return fieldHtml(t, f); }).join('') +
        '<div class="ga-trap" aria-hidden="true"><label for="ga-site_web">Site web</label><input id="ga-site_web" name="site_web" type="text" tabindex="-1" autocomplete="off"></div>' +
        '<p class="ga-fail ga-wide" id="ga-fail" role="alert"></p>' +
        '<button type="submit" class="ga-btn ga-wide">' + t.send + '</button>' +
        '<p class="ga-note ga-wide">' + t.privacy + ' <a href="/' + t.privacyHref + '" target="_blank" rel="noopener">' + t.privacyLink + '</a></p>' +
      '</form></div>';
    overflowBefore = document.documentElement.style.overflow;
    document.documentElement.style.overflow = 'hidden';
    document.body.appendChild(box);
    document.getElementById('ga-entreprise').focus();
  }

  function close() {
    if (!box) return;
    if (box.parentNode) box.parentNode.removeChild(box);
    box = null;
    sending = false;
    document.documentElement.style.overflow = overflowBefore;
    if (returnFocus && returnFocus.focus) { try { returnFocus.focus(); } catch (e) {} }
  }

  // Returns the error message for a field, or '' when it is fine.
  function problem(t, name, value) {
    if (!value) return t.required;
    if (name === 'email' && !EMAIL_RE.test(value)) return t.badEmail;
    return '';
  }

  function showProblem(name, message) {
    var input = document.getElementById('ga-' + name);
    var err = document.getElementById('ga-' + name + '-err');
    if (message) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
    err.textContent = message;
  }

  function setSending(on) {
    var t = TEXT[openLang];
    var b = box && box.querySelector('.ga-btn');
    sending = on;
    if (!b) return;
    b.textContent = on ? t.sending : t.send;
    if (on) b.setAttribute('aria-disabled', 'true'); else b.removeAttribute('aria-disabled');
  }

  function showFailure() {
    var p = document.getElementById('ga-fail');
    if (!p) return;
    p.textContent = TEXT[openLang].fail;
    var a = document.createElement('a');
    a.href = 'mailto:' + EMAIL;
    a.textContent = EMAIL;
    p.appendChild(a);
    p.appendChild(document.createTextNode('.'));
  }

  function showSuccess() {
    var t = TEXT[openLang];
    var card = box.querySelector('.ga-card');
    card.innerHTML = '<button type="button" class="ga-x" data-ga="close" aria-label="' + t.close + '">×</button>' +
      '<div class="ga-done"><div class="ga-ok" aria-hidden="true"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5"></path></svg></div>' +
      '<h2 id="ga-title" tabindex="-1">' + t.okTitle + '</h2><p>' + t.okBody + '</p>' +
      '<button type="button" class="ga-btn" data-ga="close">' + t.close + '</button></div>';
    document.getElementById('ga-title').focus();
  }

  function submit(form) {
    if (sending) return;
    var t = TEXT[openLang], data = {}, firstBad = null;
    FIELDS.forEach(function (f) {
      data[f.name] = form.elements[f.name].value.replace(/\s+/g, ' ').trim();
      var message = problem(t, f.name, data[f.name]);
      showProblem(f.name, message);
      if (message && !firstBad) firstBad = f.name;
    });
    document.getElementById('ga-fail').textContent = '';
    if (firstBad) { document.getElementById('ga-' + firstBad).focus(); return; }

    data.site_web = form.elements.site_web.value;
    data.origine = source;
    data.page = window.location.pathname;
    data.langue = openLang;
    setSending(true);

    var current = box;
    var aborter = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () { if (aborter) aborter.abort(); }, TIMEOUT_MS);
    fetch(ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
      signal: aborter ? aborter.signal : undefined
    }).then(function (r) {
      return r.ok ? r.json() : { ok: false };
    }).then(function (answer) {
      clearTimeout(timer);
      if (box !== current) return;                    // closed meanwhile
      setSending(false);
      if (answer && answer.ok === true) showSuccess(); else showFailure();
    }).catch(function () {
      clearTimeout(timer);
      if (box !== current) return;
      setSending(false);
      showFailure();
    });
  }

  // ---------- events (delegated: the page is rendered by React after load) ----------
  document.addEventListener('click', function (e) {
    var el = e.target;
    if (!el || !el.closest) return;
    var trigger = el.closest('[data-analyse]');
    if (trigger) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      open(trigger);
      return;
    }
    if (box && el.closest('#ga-box [data-ga="close"]')) close();
  });

  document.addEventListener('submit', function (e) {
    if (!e.target || e.target.id !== 'ga-form') return;
    e.preventDefault();
    submit(e.target);
  });

  // An error message goes away as soon as the field is corrected.
  document.addEventListener('input', function (e) {
    var el = e.target;
    if (!box || !el || !el.closest || !el.closest('#ga-form') || el.getAttribute('aria-invalid') !== 'true') return;
    if (!problem(TEXT[openLang], el.name, el.value.trim())) showProblem(el.name, '');
  });

  document.addEventListener('keydown', function (e) {
    if (!box) return;
    if (e.key === 'Escape' || e.key === 'Esc') { close(); return; }
    if (e.key !== 'Tab') return;
    // Keep the keyboard focus inside the dialog.
    var items = Array.prototype.filter.call(box.querySelectorAll('button, input, a[href]'), function (n) { return n.tabIndex >= 0; });
    var first = items[0], last = items[items.length - 1], active = document.activeElement;
    if (!box.contains(active)) { e.preventDefault(); first.focus(); }
    else if (e.shiftKey && (active === first || active.id === 'ga-title')) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && active === last) { e.preventDefault(); first.focus(); }
  });
})();
