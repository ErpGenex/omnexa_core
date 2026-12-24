// Recover from stale CSRF tokens.
//
// Frappe stores csrf_token inside the server-side session and regenerates it
// on full page renders. Requests that resume a session before the token is
// first generated can later flush a stale session copy back to the cache,
// wiping the token; the next page load then issues a NEW token while already
// open SPA pages keep sending the old one. Every subsequent POST then fails
// with CSRFTokenError until the user manually reloads.
//
// This guard registers a global error handler that reloads the page once so a
// fresh token is issued. A 30s cooldown in sessionStorage prevents reload
// loops if the token keeps changing.
(function () {
	var KEY = "__egx_csrf_reload_at";
	var COOLDOWN_MS = 30000;
	var attempts = 0;

	function handler() {
		var last = parseInt(window.sessionStorage.getItem(KEY) || "0", 10);
		if (Date.now() - last < COOLDOWN_MS) {
			return;
		}
		window.sessionStorage.setItem(KEY, String(Date.now()));
		setTimeout(function () {
			window.location.reload();
		}, 400);
	}

	function install() {
		if (window.frappe && frappe.request && frappe.request.on_error) {
			frappe.request.on_error("CSRFTokenError", handler);
			return;
		}
		if (attempts++ < 100) {
			setTimeout(install, 100);
		}
	}

	install();
})();
