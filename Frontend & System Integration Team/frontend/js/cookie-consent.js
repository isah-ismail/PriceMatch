(() => {
    const KEY = "pricematch-cookie-consent-v1";
    const t = value => window.pmT?.(value) || value;
    const readConsent = () => {
        try {
            const value = JSON.parse(localStorage.getItem(KEY) || "null");
            return value && value.necessary === true ? value : null;
        } catch { return null; }
    };
    const saveConsent = analytics => {
        try {
            localStorage.setItem(KEY, JSON.stringify({
                necessary:true,
                analytics:Boolean(analytics),
                savedAt:new Date().toISOString()
            }));
        } catch {}
        closeBanner();
    };

    let banner = null;
    function closeBanner() {
        banner?.remove();
        banner = null;
    }

    function make(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function openBanner(showSettings = false, initialAnalytics = null) {
        closeBanner();
        banner = make("section", "cookie-consent-banner");
        banner.setAttribute("role", "dialog");
        banner.setAttribute("aria-modal", "false");
        banner.setAttribute("aria-label", t("Cookie settings"));

        const copy = make("div", "cookie-consent-copy");
        copy.append(
            make("h2", "", t("Your privacy, your choice")),
            make("p", "", t("Fiyatto uses essential browser storage to remember your choices and keep the site working. Optional analytics are off unless you choose to allow them."))
        );

        const buttons = make("div", "cookie-consent-actions");
        const settingsButton = make("button", "cookie-button cookie-button-quiet", t("Settings"));
        settingsButton.type = "button";
        const rejectButton = make("button", "cookie-button cookie-button-outline", t("Reject (optional)"));
        rejectButton.type = "button";
        const acceptButton = make("button", "cookie-button cookie-button-primary", t("Accept all"));
        acceptButton.type = "button";
        settingsButton.addEventListener("click", () => {
            const panel = banner.querySelector(".cookie-preferences");
            panel.hidden = !panel.hidden;
            settingsButton.setAttribute("aria-expanded", String(!panel.hidden));
        });
        rejectButton.addEventListener("click", () => saveConsent(false));
        acceptButton.addEventListener("click", () => saveConsent(true));
        buttons.append(settingsButton, rejectButton, acceptButton);

        const panel = make("div", "cookie-preferences");
        panel.hidden = !showSettings;
        const essentialRow = make("div", "cookie-preference-row");
        const essentialCopy = make("div");
        essentialCopy.append(make("strong", "", t("Essential storage")), make("small", "", t("Always active")));
        const essential = make("input");
        essential.type = "checkbox";
        essential.checked = true;
        essential.disabled = true;
        essential.setAttribute("aria-label", t("Essential storage"));
        essentialRow.append(essentialCopy, essential);

        const analyticsRow = make("label", "cookie-preference-row");
        const analyticsCopy = make("div");
        analyticsCopy.append(make("strong", "", t("Optional analytics")), make("small", "", t("Allow optional analytics")));
        const analytics = make("input");
        analytics.type = "checkbox";
        analytics.checked = initialAnalytics === null ? readConsent()?.analytics === true : Boolean(initialAnalytics);
        analytics.setAttribute("aria-label", t("Optional analytics"));
        analyticsRow.append(analyticsCopy, analytics);

        const save = make("button", "cookie-button cookie-button-primary", t("Save choices"));
        save.type = "button";
        save.addEventListener("click", () => saveConsent(analytics.checked));
        panel.append(essentialRow, analyticsRow, save);

        const policy = make("a", "cookie-policy-link", t("Cookie policy"));
        policy.href = "pages/cookies.html";
        if (window.location.pathname.includes("/pages/")) policy.href = "cookies.html";

        banner.append(copy, policy, buttons, panel);
        document.body.appendChild(banner);
        if (showSettings) banner.querySelector(".cookie-preferences")?.scrollIntoView({ block:"nearest" });
    }

    document.addEventListener("DOMContentLoaded", () => {
        if (!readConsent()) openBanner();
        const footer = document.querySelector(".footer-bottom");
        if (footer && !document.getElementById("cookieSettingsLink")) {
            const button = make("button", "cookie-settings-link", t("Cookie settings"));
            button.type = "button";
            button.addEventListener("click", () => openBanner(true));
            footer.appendChild(button);
        }
        document.getElementById("cookieSettingsLink")?.addEventListener("click", () => openBanner(true));
    });

    document.addEventListener("pm:language-change", () => {
        const footerLink = document.querySelector(".cookie-settings-link");
        if (footerLink) {
            footerLink.textContent = t("Cookie settings");
            footerLink.setAttribute("aria-label", t("Cookie settings"));
        }
        if (!banner) return;
        const panel = banner.querySelector(".cookie-preferences");
        const showSettings = Boolean(panel && !panel.hidden);
        const analytics = banner.querySelector('.cookie-preferences input[type="checkbox"]:not(:disabled)')?.checked
            ?? (readConsent()?.analytics === true);
        openBanner(showSettings, analytics);
    });
})();
