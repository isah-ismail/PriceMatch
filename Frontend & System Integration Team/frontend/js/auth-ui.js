(() => {
    let modal;
    let form;
    let emailInput;
    let passwordInput;
    let optInInput;
    let errorBox;
    let noteBox;
    let submitButton;
    let switchButton;
    let mode = "login";
    let notice = "";
    let returnFocus = null;
    let googleContainer = null;
    let googleChallengeData = null;
    let googlePreparing = false;
    let googleScriptPromise = null;

    const t = value => window.pmT?.(value) || value;

    function configuration() {
        return PriceMatchAPI.authConfiguration();
    }

    function renderAccountMenu() {
        const account = document.querySelector(".account-menu");
        if (!account) return;
        const user = PriceMatchAPI.currentUser();
        const login = account.querySelector('[data-auth-action="login"]');
        const register = account.querySelector('[data-auth-action="register"]');
        const logout = account.querySelector('[data-auth-action="logout"]');
        const userLabel = account.querySelector("[data-account-user]");
        const status = configuration();

        if (login) login.hidden = Boolean(user);
        if (register) register.hidden = Boolean(user);
        if (logout) logout.hidden = !user;
        if (userLabel) {
            userLabel.hidden = !user;
            userLabel.textContent = user ? user.email : "";
        }

        const loginStatus = account.querySelector('[data-auth-status="login"]');
        const registerStatus = account.querySelector('[data-auth-status="register"]');
        if (loginStatus) {
            loginStatus.textContent = status.enabled ? "" : t(status.reason);
            loginStatus.hidden = status.enabled;
        }
        if (registerStatus) {
            const message = !status.enabled ? status.reason : (!status.registrationEnabled ? "Registration is not enabled for this deployment yet." : "");
            registerStatus.textContent = message ? t(message) : "";
            registerStatus.hidden = !message;
        }
        account.querySelectorAll("a").forEach(link => {
            link.setAttribute("aria-disabled", user ? "false" : "true");
        });
    }

    function buildModal() {
        if (modal) return;
        modal = document.createElement("div");
        modal.className = "pm-modal-backdrop";
        modal.hidden = true;
        modal.innerHTML = `
            <section class="pm-auth-dialog" role="dialog" aria-modal="true" aria-labelledby="pmAuthTitle">
                <button class="pm-modal-close" type="button" aria-label="Close dialog">×</button>
                <span class="pm-modal-eyebrow">${t("FIYATTO ACCOUNT")}</span>
                <h2 id="pmAuthTitle"></h2>
                <p class="pm-auth-note" role="status"></p>
                <form id="pmAuthForm" novalidate>
                    <label class="pm-form-field">
                        <span class="pm-auth-email-label"></span>
                        <input id="pmAuthEmail" name="email" type="email" autocomplete="email" required maxlength="254">
                    </label>
                    <label class="pm-form-field">
                        <span class="pm-auth-password-label"></span>
                        <input id="pmAuthPassword" name="password" type="password" autocomplete="current-password" required maxlength="128">
                    </label>
                    <label class="pm-opt-in" hidden>
                        <input id="pmAuthOptIn" type="checkbox">
                        <span class="pm-auth-optin-label"></span>
                    </label>
                    <p class="pm-auth-error" role="alert" hidden></p>
                    <button class="pm-auth-submit" type="submit"></button>
                </form>
                <div class="pm-google-auth">
                    <div class="pm-auth-divider"><span></span></div>
                    <div id="pmGoogleButton" class="pm-google-button-host"></div>
                    <p class="pm-google-note" role="status"></p>
                </div>
                <p class="pm-auth-switch"><span></span><button type="button"></button></p>
                <p class="pm-auth-footnote"></p>
            </section>`;
        document.body.appendChild(modal);
        form = modal.querySelector("#pmAuthForm");
        emailInput = modal.querySelector("#pmAuthEmail");
        passwordInput = modal.querySelector("#pmAuthPassword");
        optInInput = modal.querySelector("#pmAuthOptIn");
        errorBox = modal.querySelector(".pm-auth-error");
        noteBox = modal.querySelector(".pm-auth-note");
        submitButton = modal.querySelector(".pm-auth-submit");
        switchButton = modal.querySelector(".pm-auth-switch button");
        googleContainer = modal.querySelector("#pmGoogleButton");

        modal.querySelector(".pm-modal-close").addEventListener("click", closeModal);
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal();
        });
        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && modal && !modal.hidden) closeModal();
        });
        switchButton.addEventListener("click", () => openAuth(mode === "login" ? "register" : "login"));
        form.addEventListener("submit", submitAuth);
    }

    function loadGoogleIdentityServices() {
        if (window.google?.accounts?.id) return Promise.resolve();
        if (googleScriptPromise) return googleScriptPromise;

        googleScriptPromise = new Promise((resolve, reject) => {
            let script = document.getElementById("pmGoogleIdentityScript");
            if (!script) {
                script = document.createElement("script");
                script.id = "pmGoogleIdentityScript";
                script.src = "https://accounts.google.com/gsi/client";
                script.async = true;
                script.defer = true;
                document.head.appendChild(script);
            }
            const ready = () => window.google?.accounts?.id ? resolve() : reject(new Error(t("Google sign-in could not be completed. Please try again.")));
            script.addEventListener("load", ready, { once:true });
            script.addEventListener("error", () => reject(new Error(t("Google sign-in is temporarily unavailable. Please try again."))), { once:true });
            if (window.google?.accounts?.id) resolve();
        }).catch(error => {
            googleScriptPromise = null;
            throw error;
        });
        return googleScriptPromise;
    }

    function renderGoogleUnavailable(message) {
        if (!googleContainer) return;
        googleChallengeData = null;
        googleContainer.replaceChildren();

        const button = document.createElement("button");
        button.type = "button";
        button.className = "pm-google-fallback";
        button.disabled = true;
        button.setAttribute("aria-label", t("Continue with Google"));

        const logo = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        logo.setAttribute("viewBox", "0 0 48 48");
        logo.setAttribute("aria-hidden", "true");
        logo.innerHTML = '<path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.8-.4-4.1H24v7.8h11a9.4 9.4 0 0 1-4.1 6.2v5.1h6.6c3.9-3.6 6.1-8.8 6.1-15Z"/><path fill="#34A853" d="M24 44c5.5 0 10.1-1.8 13.5-4.8l-6.6-5.1c-1.8 1.2-4.1 2-6.9 2-5.3 0-9.8-3.6-11.4-8.4H5.8v5.3A20 20 0 0 0 24 44Z"/><path fill="#FBBC05" d="M12.6 27.7a12 12 0 0 1 0-7.4V15H5.8a20 20 0 0 0 0 18l6.8-5.3Z"/><path fill="#EA4335" d="M24 11.9c3 0 5.7 1 7.8 3.1l5.8-5.8A19.3 19.3 0 0 0 24 4a20 20 0 0 0-18.2 11l6.8 5.3c1.6-4.8 6.1-8.4 11.4-8.4Z"/>';
        const label = document.createElement("span");
        label.textContent = t("Continue with Google");
        button.append(logo, label);
        googleContainer.appendChild(button);

        const note = modal?.querySelector(".pm-google-note");
        if (note) {
            note.textContent = t(message || "Google sign-in is not enabled for this deployment yet.");
            note.hidden = false;
        }
    }

    async function prepareGoogleSignIn() {
        if (!googleContainer || googlePreparing) return;
        const status = configuration();
        if (!status.enabled || !status.googleEnabled) {
            renderGoogleUnavailable("Google sign-in is not enabled for this deployment yet.");
            return;
        }

        googlePreparing = true;
        googleChallengeData = null;
        const note = modal.querySelector(".pm-google-note");
        if (note) {
            note.textContent = t("Loading Google sign-in…");
            note.hidden = false;
        }
        googleContainer.replaceChildren();

        try {
            const challenge = await PriceMatchAPI.googleChallenge();
            await loadGoogleIdentityServices();
            googleChallengeData = challenge;

            const width = Math.max(220, Math.min(360, Math.floor(googleContainer.getBoundingClientRect().width || 320)));
            window.google.accounts.id.initialize({
                client_id: challenge.client_id,
                nonce: challenge.nonce,
                callback: handleGoogleCredential
            });
            window.google.accounts.id.renderButton(googleContainer, {
                type: "standard",
                theme: "outline",
                size: "large",
                text: "continue_with",
                shape: "rectangular",
                logo_alignment: "left",
                width
            });
            if (note) {
                note.textContent = "";
                note.hidden = true;
            }
        } catch (error) {
            renderGoogleUnavailable(error.message || "Google sign-in could not be completed. Please try again.");
        } finally {
            googlePreparing = false;
        }
    }

    async function handleGoogleCredential(response) {
        const challenge = googleChallengeData?.challenge;
        if (!response?.credential || !challenge) {
            renderGoogleUnavailable("Google sign-in could not be completed. Please try again.");
            return;
        }

        googleChallengeData = null;
        const note = modal?.querySelector(".pm-google-note");
        if (note) {
            note.textContent = t("Loading Google sign-in…");
            note.hidden = false;
        }
        try {
            const user = await PriceMatchAPI.googleLogin(response.credential, challenge);
            renderAccountMenu();
            closeModal();
            document.dispatchEvent(new CustomEvent("pm:auth-change", { detail: { user } }));
        } catch (error) {
            renderGoogleUnavailable(error.message || "Google sign-in could not be completed. Please try again.");
            if (configuration().enabled && configuration().googleEnabled) {
                window.setTimeout(() => {
                    if (modal && !modal.hidden) prepareGoogleSignIn();
                }, 0);
            }
        }
    }

    function updateModalText() {
        const status = configuration();
        const isRegister = mode === "register";
        modal.querySelector("#pmAuthTitle").textContent = t(isRegister ? "Create your Fiyatto account" : "Welcome back");
        modal.querySelector(".pm-auth-email-label").textContent = t("Email address");
        modal.querySelector(".pm-auth-password-label").textContent = t("Password");
        modal.querySelector(".pm-auth-optin-label").textContent = t("Email me about product updates");
        modal.querySelector(".pm-opt-in").hidden = !isRegister;
        passwordInput.autocomplete = isRegister ? "new-password" : "current-password";
        passwordInput.minLength = isRegister ? 15 : 1;
        passwordInput.placeholder = isRegister ? t("15–128 characters") : "";
        submitButton.textContent = t(isRegister ? "Register" : "Sign in");
        modal.querySelector(".pm-auth-switch span").textContent = t(isRegister ? "Already have an account?" : "Don't have an account?");
        switchButton.textContent = t(isRegister ? "Sign in" : "Register");
        modal.querySelector(".pm-auth-footnote").textContent = t("Email verification and password recovery are not available yet.");
        const blocked = !status.enabled || (isRegister && !status.registrationEnabled);
        const googleAuth = modal.querySelector(".pm-google-auth");
        if (googleAuth) googleAuth.hidden = isRegister;
        submitButton.disabled = blocked;
        noteBox.textContent = notice || (blocked
            ? t(!status.enabled ? status.reason : "Registration is not enabled for this deployment yet.")
            : "");
        noteBox.hidden = !noteBox.textContent;
        errorBox.hidden = true;
    }

    function openAuth(nextMode = "login", nextNotice = "") {
        buildModal();
        mode = nextMode === "register" ? "register" : "login";
        notice = nextNotice;
        returnFocus = document.activeElement;
        emailInput.value = "";
        passwordInput.value = "";
        optInInput.checked = false;
        updateModalText();
        modal.hidden = false;
        prepareGoogleSignIn();
        document.body.classList.add("pm-modal-open");
        emailInput.focus();
    }

    function closeModal() {
        if (!modal || modal.hidden) return;
        modal.hidden = true;
        document.body.classList.remove("pm-modal-open");
        returnFocus?.focus?.();
    }

    async function submitAuth(event) {
        event.preventDefault();
        errorBox.hidden = true;
        const email = emailInput.value.trim();
        const password = passwordInput.value;
        if (!email || !emailInput.validity.valid || !password) {
            errorBox.textContent = t("Please enter a valid email address and password.");
            errorBox.hidden = false;
            return;
        }
        if (mode === "register" && (password.length < 15 || password.length > 128)) {
            errorBox.textContent = t("Passwords must be between 15 and 128 characters.");
            errorBox.hidden = false;
            return;
        }

        const status = configuration();
        if (!status.enabled || (mode === "register" && !status.registrationEnabled)) {
            noteBox.textContent = t(!status.enabled ? status.reason : "Registration is not enabled for this deployment yet.");
            noteBox.hidden = false;
            return;
        }

        submitButton.disabled = true;
        submitButton.textContent = t("Please wait…");
        try {
            if (mode === "register") {
                await PriceMatchAPI.register(email, password, optInInput.checked);
                notice = t("Account created. Please sign in.");
                mode = "login";
                passwordInput.value = "";
                optInInput.checked = false;
                updateModalText();
                noteBox.textContent = notice;
                noteBox.hidden = false;
            } else {
                const user = await PriceMatchAPI.login(email, password);
                renderAccountMenu();
                closeModal();
                document.dispatchEvent(new CustomEvent("pm:auth-change", { detail: { user } }));
            }
        } catch (error) {
            errorBox.textContent = t(error.message) || t("Authentication could not be completed. Please try again.");
            errorBox.hidden = false;
        } finally {
            submitButton.disabled = !configuration().enabled || (mode === "register" && !configuration().registrationEnabled);
            submitButton.textContent = t(mode === "register" ? "Register" : "Sign in");
        }
    }

    async function handleAccountAction(event) {
        const button = event.target.closest("[data-auth-action]");
        if (!button) return;
        event.preventDefault();
        const action = button.dataset.authAction;
        if (action === "login") openAuth("login");
        if (action === "register") openAuth("register");
        if (action === "logout") {
            button.disabled = true;
            try {
                await PriceMatchAPI.logout();
                window.pmFavoriteIds = new Set();
                renderAccountMenu();
                document.dispatchEvent(new CustomEvent("pm:auth-change", { detail: { user: null } }));
            } catch (error) {
                window.alert(t(error.message));
            } finally {
                button.disabled = false;
            }
        }
    }

    async function restoreSession() {
        if (!PriceMatchAPI.isAuthenticated()) {
            renderAccountMenu();
            return;
        }
        try {
            await PriceMatchAPI.me();
        } catch {
            // Expired or revoked sessions are cleared by the API client.
        }
        renderAccountMenu();
    }

    window.pmOpenAuth = openAuth;
    document.addEventListener("click", handleAccountAction);
    document.addEventListener("pm:auth-required", () => openAuth("login"));
    document.addEventListener("pm:language-change", () => {
        if (modal && !modal.hidden) updateModalText();
        renderAccountMenu();
    });
    document.addEventListener("pm:auth-change", renderAccountMenu);
    document.addEventListener("DOMContentLoaded", () => {
        buildModal();
        renderAccountMenu();
        restoreSession();
    });
})();
