/* /design/#start question form. Same two paths as /sites/assets/order.js:
   - SITE_ORDER_CONFIG.ACTION_URL set: POST the answers to that MailerLite embedded form, show the confirmation.
   - ACTION_URL empty or the post fails: email fallback (copy answers, open the visitor's email app with a fixed subject and NO body).
   No other third-party calls. Tier buttons that link to "#start" with data-package preselect the package. */
(function () {
  "use strict";
  var FALLBACK_SUBJECT = "Design request";
  function oc() { return window.SITE_ORDER_CONFIG || {}; }
  function contact() { return (window.SITE_CONFIG || {}).CONTACT_EMAIL || "ruel@getcyberdadkit.com"; }
  function normUrl(v) { v = String(v || "").trim(); if (!v) return ""; if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(v)) v = "https://" + v; return v; }
  function validUrl(v) {
    try { var u = new URL(normUrl(v)); return (u.protocol === "https:" || u.protocol === "http:") && /^[^.\s]+(\.[^.\s]+)+$/.test(u.hostname) && /[a-z]{2,}$/i.test(u.hostname) && !/\s/.test(v.trim()); }
    catch (e) { return false; }
  }
  function validEmail(v) { return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(v || "").trim()); }
  var RULES = {
    business_name: function (v) { return v ? "" : "Enter your business name."; },
    contact_name: function (v) { return v ? "" : "Enter your name."; },
    email: function (v) { return !v ? "Enter your email address." : validEmail(v) ? "" : "Enter an email address like name@yourbusiness.com."; },
    current_url: function (v) { return !v || validUrl(v) ? "" : "Enter a web address like yourbusiness.com, or leave it empty."; },
    package: function (v) { return v ? "" : "Choose a package, or \"Not sure yet\"."; },
    what_you_want: function (v) { return v ? "" : "Tell us about your business and what you need."; },
    consent: function (v) { return v === "yes" ? "" : "Tick the box so we can email you about this request."; }
  };
  var LABELS = { business_name: "Business name", contact_name: "Your name", email: "Email", current_url: "Website or social page",
    package: "Package", what_you_want: "About my business", deadline: "Deadline", consent: "OK to email me about this request" };
  function values(form) {
    var g = function (n) { var el = form.elements[n]; return el ? String(el.value || "").trim() : ""; };
    var pkg = form.querySelector('input[name="package"]:checked');
    return { business_name: g("business_name"), contact_name: g("contact_name"), email: g("email"),
      current_url: g("current_url") ? normUrl(g("current_url")) : "", package: pkg ? pkg.value : "",
      what_you_want: g("what_you_want"), deadline: g("deadline"),
      consent: form.elements.consent && form.elements.consent.checked ? "yes" : "no" };
  }
  function answersText(d) {
    var lines = ["Design request", ""];
    Object.keys(LABELS).forEach(function (k) { if (d[k]) lines.push(LABELS[k] + ": " + d[k]); });
    return lines.join("\n");
  }
  function setError(form, name, msg) {
    var err = document.getElementById("of-err-" + name); if (!err) return;
    err.textContent = msg; err.hidden = !msg;
    Array.prototype.forEach.call(form.querySelectorAll('[name="' + name + '"]'), function (el) { if (msg) el.setAttribute("aria-invalid", "true"); else el.removeAttribute("aria-invalid"); });
  }
  function validate(form) {
    var d = values(form), bad = [];
    Object.keys(RULES).forEach(function (k) {
      var raw = k === "current_url" ? (form.elements.current_url.value || "").trim() : d[k];
      var m = RULES[k](raw); setError(form, k, m); if (m) bad.push(k);
    });
    return bad;
  }
  function copyText(text) {
    function legacy() { try { var t = document.createElement("textarea"); t.value = text; t.setAttribute("readonly", ""); t.style.position = "fixed"; t.style.opacity = "0"; document.body.appendChild(t); t.select(); var ok = document.execCommand("copy"); t.remove(); return ok; } catch (e) { return false; } }
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return legacy(); });
    return Promise.resolve(legacy());
  }
  function mailtoHref() { return "mailto:" + contact() + "?subject=" + encodeURIComponent(FALLBACK_SUBJECT); }
  function postMailerLite(d) {
    var c = oc(), body = new URLSearchParams();
    Object.keys(c.FIELDS || {}).forEach(function (k) { if (d[k] !== undefined && d[k] !== "") body.append(c.FIELDS[k], d[k]); });
    Object.keys(c.EXTRA || {}).forEach(function (k) { body.append(k, c.EXTRA[k]); });
    var ctl = window.AbortController ? new AbortController() : null, timer = ctl && setTimeout(function () { ctl.abort(); }, c.TIMEOUT_MS || 15000);
    return fetch(c.ACTION_URL, { method: "POST", mode: "cors", credentials: "omit", body: body, signal: ctl ? ctl.signal : undefined, referrerPolicy: "strict-origin" })
      .then(function (r) { if (!r.ok) return false; return r.json().then(function (j) { return !!(j && j.success); }, function () { return false; }); }, function () { return false; })
      .then(function (ok) { if (timer) clearTimeout(timer); return ok; });
  }
  function show(form, panelId, d) {
    var p = document.getElementById(panelId); if (!p) return;
    form.hidden = true;
    ["order-done", "order-fallback"].forEach(function (id) { var x = document.getElementById(id); if (x) x.hidden = id !== panelId; });
    var biz = p.querySelector("[data-order-biz]"); if (biz) biz.textContent = d.business_name;
    p.focus();
  }
  function fallback(form, d, failed) {
    var fb = document.getElementById("order-fallback"), text = answersText(d); if (!fb) return;
    var open = fb.querySelector("[data-order-mailto]"); if (open) open.href = mailtoHref();
    var why = fb.querySelector("[data-order-failed]"); if (why) why.hidden = !failed;
    var st = fb.querySelector("[data-order-copied]"), cp = fb.querySelector("[data-order-copy]");
    if (cp) cp.onclick = function () { copyText(text).then(function (ok) { st.textContent = ok ? "Answers copied. Paste them into the email." : "Couldn't copy. Please type your answers into the email."; }); };
    copyText(text).then(function (ok) { if (st) st.textContent = ok ? "Your answers are copied. Paste them into the email." : "Use Copy my answers."; show(form, "order-fallback", d); });
  }
  function init() {
    var form = document.getElementById("order-form"); if (!form) return;
    var status = form.querySelector(".form-status"), btn = form.querySelector('button[type="submit"]');
    var live = !!(oc().ACTION_URL && /^https:\/\//.test(oc().ACTION_URL));
    form.setAttribute("data-mode", live ? "mailerlite" : "email-fallback");
    if (btn) { btn.textContent = live ? "Send my question" : "Continue to email my question"; btn.disabled = false; }
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("a[data-package]"); if (!a) return;
      var r = form.querySelector('input[name="package"][value="' + a.getAttribute("data-package").replace(/"/g, "") + '"]'); if (r) r.checked = true;
    });
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (form.getAttribute("aria-busy") === "true") return;
      var bad = validate(form);
      if (bad.length) {
        status.textContent = (bad.length === 1 ? "1 answer needs" : bad.length + " answers need") + " fixing: " + bad.map(function (k) { return LABELS[k]; }).join(", ") + ".";
        var first = form.querySelector('[name="' + bad[0] + '"]'); if (first) first.focus();
        return;
      }
      status.textContent = "";
      var d = values(form);
      if (form.elements.website_hp && form.elements.website_hp.value) { show(form, "order-done", d); return; } // spam trap: pretend success, send nothing
      if (!live) { fallback(form, d, false); if (!window.SITE_NO_NAVIGATE) window.location.href = mailtoHref(); return; }
      form.setAttribute("aria-busy", "true"); btn.disabled = true; status.textContent = "Sending your question...";
      postMailerLite(d).then(function (ok) {
        form.removeAttribute("aria-busy"); btn.disabled = false; status.textContent = "";
        if (ok) show(form, "order-done", d); else fallback(form, d, true);
      });
    });
  }
  window.DesignOrder = { validUrl: validUrl, answersText: answersText, mailtoHref: mailtoHref };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
