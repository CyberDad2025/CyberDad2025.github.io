/* /thanks/: fire one GA4 purchase event per Stripe checkout session_id.
   Uses the site GA4 tag (window.gtag from _includes/ga4.html, G-5B1LNCPB56).
   Prices match _data/paycheck_planner.yml and paycheck-planner/assets/paycheck-planner.js.
   No PII is read or sent. If session_id is missing, no event is sent.
   ?qa=1 is an alias of the site cdk_qa convention: it sets localStorage cdk_qa=1
   and tags the event with traffic_type=internal and qa=1 so QA is not counted as a buyer
   once the Internal Traffic data filter is Active. */
(function () {
  'use strict';
  var PRODUCTS = {
    planner: { item_id: 'paycheck-planner', item_name: 'Paycheck Planner', price: 19.99, item_category: 'digital download' },
    bundle: { item_id: 'paycheck-planner-plus-bundle', item_name: 'Paycheck Planner Plus Bundle', price: 39.00, item_category: 'digital download' }
  };

  function qs() {
    try { return new URLSearchParams(location.search); } catch (err) { return new URLSearchParams(); }
  }

  function sessionId(params) {
    var raw = params.get('session_id');
    if (raw == null) return '';
    var s = String(raw).trim();
    if (!s || s === '{CHECKOUT_SESSION_ID}') return '';
    return s;
  }

  function isQa(params) {
    var flagged = params.get('qa') === '1' || params.get('cdk_qa') === '1';
    try {
      if (flagged) localStorage.setItem('cdk_qa', '1');
      else if (params.get('cdk_qa') === '0') localStorage.removeItem('cdk_qa');
      return flagged || localStorage.getItem('cdk_qa') === '1';
    } catch (err) {
      return flagged;
    }
  }

  var params = qs();
  var sid = sessionId(params);
  if (!sid) return;

  var key = 'cdk_purchase_' + sid;
  try {
    if (sessionStorage.getItem(key) === '1' || localStorage.getItem(key) === '1') return;
  } catch (err) {}

  var product = PRODUCTS[(params.get('product') || '').trim()];
  var eventParams = { transaction_id: sid, currency: 'USD' };
  if (product) {
    eventParams.value = product.price;
    eventParams.items = [{
      item_id: product.item_id,
      item_name: product.item_name,
      item_category: product.item_category,
      price: product.price,
      quantity: 1
    }];
  }
  if (isQa(params)) {
    eventParams.traffic_type = 'internal';
    eventParams.qa = '1';
  }

  if (typeof window.gtag !== 'function') return;
  try { window.gtag('event', 'purchase', eventParams); } catch (err) { return; }
  try {
    sessionStorage.setItem(key, '1');
    localStorage.setItem(key, '1');
  } catch (err) {}
})();
