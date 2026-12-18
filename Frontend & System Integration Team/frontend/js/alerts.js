const alertList = document.getElementById("alertList");
const alertLoading = document.getElementById("alertLoading");
const alertError = document.getElementById("alertError");
const alertErrorMessage = document.getElementById("alertErrorMessage");
const alertEmpty = document.getElementById("alertEmpty");
const alertAuthRequired = document.getElementById("alertAuthRequired");
const t = value => window.pmT?.(value) || value;

function setAlertState(state) {
    alertLoading.hidden = state !== "loading";
    alertError.hidden = state !== "error";
    alertEmpty.hidden = state !== "empty";
    alertAuthRequired.hidden = state !== "auth";
    alertList.hidden = state !== "list";
}

function makeText(tag, className, value) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    element.textContent = value ?? "";
    return element;
}

function renderAlert(alert) {
    const card = document.createElement("article");
    card.className = "price-alert-card";
    card.dataset.alertId = String(alert.alert_id);

    const product = alert.product || {};
    const heading = document.createElement("div");
    heading.className = "price-alert-heading";
    const copy = document.createElement("div");
    copy.className = "price-alert-copy";
    const name = makeText("h3", "api-source-text", product.name || t("Product"));
    const meta = makeText("p", "", product.brand?.name || product.category?.name || "");
    copy.append(name, meta);

    const status = makeText("span", "price-alert-status", alert.triggered ? t("Triggered") : alert.is_active ? t("Active") : t("Paused"));
    status.classList.add(alert.triggered ? "is-triggered" : alert.is_active ? "is-active" : "is-paused");
    heading.append(copy, status);

    const prices = document.createElement("div");
    prices.className = "price-alert-values";
    const target = document.createElement("div");
    target.append(
        makeText("span", "price-alert-label", t("Target")),
        makeText("strong", "", window.pmFormatPrice?.(alert.target_price, alert.currency || "TRY") || String(alert.target_price))
    );
    const observed = document.createElement("div");
    observed.append(
        makeText("span", "price-alert-label", t("Observed price")),
        makeText("strong", "", window.pmFormatPrice?.(alert.observed_price, alert.currency || "TRY") || t("Price unavailable"))
    );
    prices.append(target, observed);

    const actions = document.createElement("div");
    actions.className = "price-alert-actions";
    const view = document.createElement("a");
    view.className = "price-alert-view";
    view.href = "product.html?id=" + encodeURIComponent(product.product_id || "");
    view.textContent = t("View product");
    actions.appendChild(view);

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "price-alert-action";
    toggle.dataset.alertAction = "toggle";
    toggle.textContent = t(alert.is_active ? "Pause alert" : "Resume alert");
    actions.appendChild(toggle);

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "price-alert-action is-danger";
    remove.dataset.alertAction = "delete";
    remove.textContent = t("Delete alert");
    actions.appendChild(remove);

    card.append(heading, prices, actions);
    return card;
}

async function loadAlerts() {
    if (!PriceMatchAPI.isAuthenticated()) {
        alertList.replaceChildren();
        setAlertState("auth");
        return;
    }

    setAlertState("loading");
    alertList.replaceChildren();
    try {
        const alerts = await PriceMatchAPI.alerts(false);
        alerts.forEach(alert => alertList.appendChild(renderAlert(alert)));
        setAlertState(alerts.length ? "list" : "empty");
    } catch (error) {
        if (error.code === "auth_required" || error.code === "auth_unavailable") {
            setAlertState("auth");
            return;
        }
        alertErrorMessage.textContent = t(error.message);
        setAlertState("error");
    }
}

alertList?.addEventListener("click", async event => {
    const button = event.target.closest("[data-alert-action]");
    if (!button) return;
    const card = button.closest("[data-alert-id]");
    if (!card) return;
    const alertId = card.dataset.alertId;
    const action = button.dataset.alertAction;
    button.disabled = true;
    try {
        if (action === "toggle") {
            const alert = (await PriceMatchAPI.alerts(false)).find(item => String(item.alert_id) === alertId);
            if (alert) await PriceMatchAPI.updateAlert(alertId, !alert.is_active);
        } else if (action === "delete") {
            if (!window.confirm(t("Delete this price alert?"))) return;
            await PriceMatchAPI.deleteAlert(alertId);
        }
        await loadAlerts();
    } catch (error) {
        window.alert(t(error.message));
    } finally {
        button.disabled = false;
    }
});

document.getElementById("alertSignInButton")?.addEventListener("click", () => {
    document.dispatchEvent(new CustomEvent("pm:auth-required"));
});
document.getElementById("alertRetryButton")?.addEventListener("click", loadAlerts);
document.addEventListener("pm:auth-change", loadAlerts);
document.addEventListener("pm:alert-created", loadAlerts);
document.addEventListener("DOMContentLoaded", loadAlerts);
