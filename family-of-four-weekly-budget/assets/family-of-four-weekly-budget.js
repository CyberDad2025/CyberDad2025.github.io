/* Family of Four Weekly Budget sales page: GA4 sign_up when the Week 1 sample form succeeds.
   Follows paycheck-planner.js section 2: success body observer plus ml_webform_success_<id> hook.
   Events go through the site GA4 tag (window.gtag from _includes/ga4.html). No cookies, no other scripts.
   sign_up still fires when cdk_qa=1, the same as the planner (that flag only changes Buy click navigation). */
(function () {
  'use strict';
  function send(name, params) {
    if (typeof window.gtag !== 'function') return false;
    try { window.gtag('event', name, params); return true; } catch (err) { return false; }
  }
  var signed = false;
  var fireSignUp = function () {
    if (signed) return; signed = true;
    send('sign_up', { method: 'mailerlite_embed', content_id: 'fof-week1-sample', transport_type: 'beacon' });
  };
  window.cdkFofSampleSignup = fireSignUp;
  var section = document.getElementById('free-sample');
  var formId = (section && section.getAttribute('data-fwb-form-id')) || '';
  var hookName = /^\d+$/.test(formId) ? ('ml_webform_success_' + formId) : '';
  var attachHook = function () {
    if (!hookName) return;
    var prev = window[hookName];
    if (prev && prev.__fwbLead) return;
    var wrapped = function () {
      fireSignUp();
      if (typeof prev === 'function' && prev !== wrapped && !prev.__fwbLead) {
        try { prev(); } catch (err) {}
      }
    };
    wrapped.__fwbLead = true;
    window[hookName] = wrapped;
  };
  attachHook();
  var root = section || document.body;
  if (root && window.MutationObserver) {
    new MutationObserver(function () {
      attachHook();
      var boxNow = (section && section.querySelector('.ml-embedded')) || document.querySelector('.ml-embedded');
      if (!boxNow) return;
      var done = boxNow.querySelector('.ml-form-successBody, .row-success');
      if (done && (done.offsetParent !== null || done.getClientRects().length)) fireSignUp();
    }).observe(root, { childList: true, subtree: true, attributes: true });
  }
})();
