(() => {
    let modal;
    let currentProduct = null, pendingProduct = null;
    document.addEventListener("pm:auth-close", () => {
        const resume = pendingProduct;
        pendingProduct = null;
        if (resume && PriceMatchAPI.isAuthenticated()) queueMicrotask(() => openAlert(resume));
    });
    const t = value => window.pmT?.(value) || value;

    function buildModal() {
        if (modal) return;
        modal = document.createElement("dialog");
        modal.addEventListener("cancel", event => { event.preventDefault(); closeModal(); });
        modal.className = "pm-modal-backdrop";
        modal.hidden = true;
        modal.innerHTML = `
            <section class="pm-auth-dialog pm-alert-dialog" role="dialog" aria-modal="true" aria-labelledby="pmAlertTitle">
                <button class="pm-modal-close" type="button" aria-label="Close dialog">×</button>
                <h2 id="pmAlertTitle"></h2>
                <p class="pm-alert-product-name"></p>
                <p class="pm-alert-note"></p>
                <form id="pmAlertForm">
                    <label class="pm-form-field"><span class="pm-alert-target-label"></span><input name="target_price" type="number" min="0.01" step="0.01" inputmode="decimal" required></label>
                    <label class="pm-form-field"><span class="pm-alert-watch-label"></span><select name="listing_id"></select></label>
                    <p class="pm-alert-error" role="alert" hidden></p>
                    <button class="pm-auth-submit" type="submit"></button>
                </form>
            </section>`;
        document.body.appendChild(modal);
        modal.querySelector(".pm-modal-close").addEventListener("click", closeModal);
        modal.addEventListener("click", event => { if (event.target === modal) closeModal(); });
        document.addEventListener("keydown", event => { if (event.key === "Escape" && !modal.hidden) closeModal(); });
        modal.querySelector("#pmAlertForm").addEventListener("submit", submitAlert);
    }

    function updateModalText() {
        if (!modal || modal.hidden || !currentProduct) return;
        modal.querySelector("#pmAlertTitle").textContent = t("Set price alert");
        modal.querySelector(".pm-alert-product-name").textContent = currentProduct.name || "";
        modal.querySelector(".pm-alert-note").textContent = t("Price alerts are evaluated against recorded observations. Email delivery is not available yet.");
        modal.querySelector(".pm-alert-target-label").textContent = t("Target price");
        modal.querySelector(".pm-alert-watch-label").textContent = t("Watch");
        modal.querySelector("#pmAlertForm button[type=submit]").textContent = t("Create alert");
    }

    function openAlert(product) {
        if (!product) return;
        if (!PriceMatchAPI.isAuthenticated()) {
            pendingProduct = product;
            document.dispatchEvent(new CustomEvent("pm:auth-required"));
            return;
        }
        buildModal();
        currentProduct = product;
        modal.hidden = false;
        if (!modal.open) modal.showModal();
        updateModalText();
        const select = modal.querySelector('select[name="listing_id"]');
        select.replaceChildren();
        const lowest = document.createElement("option");
        lowest.value = "";
        lowest.textContent = t("Lowest price for this product");
        select.appendChild(lowest);
        (product.offers || []).forEach(offer => {
            if (offer.offer_id === null || offer.offer_id === undefined) return;
            const option = document.createElement("option");
            option.value = String(offer.offer_id);
            const retailer = offer.retailer?.name || "Retailer";
            const price = window.pmFormatPrice?.(offer.price, offer.currency) || String(offer.price ?? "");
            option.textContent = retailer + " — " + price;
            select.appendChild(option);
        });
        modal.querySelector('input[name="target_price"]').value = "";
        modal.querySelector(".pm-alert-error").hidden = true;
        document.body.classList.add("pm-modal-open");
        modal.querySelector('input[name="target_price"]').focus();
    }

    function closeModal() {
        if (!modal || modal.hidden) return;
        modal.close();
        modal.hidden = true;
        document.body.classList.remove("pm-modal-open");
        currentProduct = null;
    }

    async function submitAlert(event) {
        event.preventDefault();
        if (!currentProduct) return;
        const form = event.currentTarget;
        const targetInput = form.elements.target_price;
        const select = form.elements.listing_id;
        const errorBox = modal.querySelector(".pm-alert-error");
        const button = form.querySelector('button[type="submit"]');
        const targetPrice = Number(targetInput.value);
        if (!Number.isFinite(targetPrice) || targetPrice <= 0) {
            errorBox.textContent = t("Enter a target price greater than zero.");
            errorBox.hidden = false;
            return;
        }
        button.disabled = true;
        errorBox.hidden = true;
        try {
            await PriceMatchAPI.createAlert({
                productId: currentProduct.product_id,
                targetPrice: targetPrice.toFixed(2),
                listingId: select.value || null,
                currency: currentProduct.currency || "TRY"
            });
            closeModal();
            document.dispatchEvent(new CustomEvent("pm:alert-created"));
            window.alert(t("Price alert created."));
        } catch (error) {
            if (error.code === "auth_required" || error.code === "auth_unavailable") {
                closeModal();
                document.dispatchEvent(new CustomEvent("pm:auth-required"));
            } else {
                errorBox.textContent = t(error.message);
                errorBox.hidden = false;
            }
        } finally {
            button.disabled = false;
        }
    }

    window.pmOpenPriceAlert = openAlert;
    document.addEventListener("pm:open-alert-modal", event => openAlert(event.detail?.product));
    document.addEventListener("pm:language-change", updateModalText);
    document.addEventListener("DOMContentLoaded", buildModal);
})();
