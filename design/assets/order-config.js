/* /design/#start question form config: the ONLY place to wire the /design/ form to a backend.
   GitHub Pages is static, so answers go to a MailerLite embedded form (the owner's existing $0 tool), same pattern as /sites/.

   WIRED (Dec 3, 2026): ACTION_URL is the action of MailerLite embedded form "CyberDad Kit Design order requests"
   (form 205845461694678094, group "Design order requests" 205845457333651105). Before this page goes live, in the MailerLite
   dashboard: turn double opt-in OFF on that form (it was created with it on; /sites/ runs with it off) and add the fields below
   to the form, as on the Sites form. If a post fails, times out or MailerLite doesn't answer {"success":true}, the page shows
   the email fallback (copy answers, email-app button with a FIXED subject and NO body; answers never go in a URL).
   Set ACTION_URL back to "" to use only the email fallback. No API keys or tokens here: the action URL is public by design. */
window.SITE_ORDER_CONFIG = {
  ACTION_URL: "https://assets.mailerlite.com/jsonp/1632878/forms/205845461694678094/subscribe", // MailerLite embedded-form action (method post)
  MODE: "cors",
  TIMEOUT_MS: 15000,
  FIELDS: {                    // our input name -> MailerLite field name
    email:          "fields[email]",           // default field
    contact_name:   "fields[name]",            // default field
    business_name:  "fields[company]",         // default field
    current_url:    "fields[current_website]", // custom text field (optional here)
    package:        "fields[design_package]",  // custom text field (created Dec 3, 2026)
    what_you_want:  "fields[what_you_want]",   // custom text field
    deadline:       "fields[deadline]",        // custom text field (optional)
    consent:        "fields[order_consent]"    // custom text field ("yes")
  },
  EXTRA: { "ml-submit": "1", "anticsrf": "true" }
};
