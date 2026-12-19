function formatPrice(price, currency = "TRY") {
    if (typeof window.pmFormatPrice === "function") return window.pmFormatPrice(price, currency);
    if (price === null || price === undefined || price === "") return window.pmT?.("Price unavailable") || "Price unavailable";
    const amount = Number(price);
    if (!Number.isFinite(amount)) return String(price);
    const currencyCode = /^[A-Z]{3}$/.test(currency) ? currency : "TRY";
    return new Intl.NumberFormat("tr-TR", { style: "currency", currency: currencyCode, maximumFractionDigits: 2 }).format(amount);
}

function getCategoryPlaceholder(categoryName) {
    const category = (categoryName || "").toLocaleLowerCase("tr-TR");
    if (category.includes("elect")) return "▣";
    if (category.includes("gaming")) return "✧";
    if (category.includes("fashion")) return "◇";
    if (category.includes("home")) return "⌂";
    return "✦";
}

function renderImageFallback(container, categoryName) {
    const placeholder = document.createElement("span");
    placeholder.className = "image-placeholder";
    placeholder.setAttribute("aria-hidden", "true");
    placeholder.textContent = getCategoryPlaceholder(categoryName);
    container.replaceChildren(placeholder);
}

let productImageViewer = null;
let productImageViewerOpener = null;

function getProductImageViewer() {
    if (productImageViewer) return productImageViewer;

    const dialog = document.createElement("dialog");
    dialog.className = "product-image-lightbox";
    dialog.setAttribute("aria-label", window.pmT?.("Product image preview") || "Product image preview");

    const close = document.createElement("button");
    close.className = "product-image-lightbox-close";
    close.type = "button";
    close.setAttribute("aria-label", window.pmT?.("Close image preview") || "Close image preview");
    close.textContent = "×";

    const image = document.createElement("img");
    image.alt = "";
    image.decoding = "async";

    dialog.append(close, image);
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", event => {
        if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener("close", () => {
        document.body.classList.remove("product-image-viewer-open");
        if (productImageViewerOpener?.isConnected) productImageViewerOpener.focus();
        productImageViewerOpener = null;
    });
    document.body.appendChild(dialog);
    productImageViewer = { dialog, image, close };
    return productImageViewer;
}

function openProductImageViewer(source, altText, opener) {
    const viewer = getProductImageViewer();
    productImageViewerOpener = opener;
    viewer.image.src = source;
    viewer.image.alt = altText || window.pmT?.("Product image") || "Product image";
    viewer.dialog.setAttribute("aria-label", window.pmT?.("Product image preview") || "Product image preview");
    viewer.close.setAttribute("aria-label", window.pmT?.("Close image preview") || "Close image preview");
    document.body.classList.add("product-image-viewer-open");
    if (!viewer.dialog.open) viewer.dialog.showModal();
    viewer.close.focus({ preventScroll: true });
}

function clearProductImageZoom(container) {
    container.classList.remove("product-image-zoomable");
    container.removeAttribute("role");
    container.removeAttribute("tabindex");
    container.removeAttribute("aria-label");
    container.removeAttribute("title");
    container.onclick = null;
    container.onkeydown = null;
}

function populateProductImage(container, imageUrl, categoryName, altText) {
    container.replaceChildren();
    clearProductImageZoom(container);
    if (imageUrl) {
        const image = document.createElement("img");
        image.src = imageUrl;
        image.alt = altText || window.pmT?.("Product image") || "Product image";
        image.loading = "lazy";
        image.decoding = "async";
        container.classList.add("product-image-zoomable");
        container.setAttribute("role", "button");
        container.setAttribute("tabindex", "0");
        container.setAttribute("aria-label", window.pmT?.("Enlarge product image") || "Enlarge product image");
        container.setAttribute("title", window.pmT?.("Enlarge product image") || "Enlarge product image");
        const openViewer = event => {
            event.preventDefault();
            openProductImageViewer(image.currentSrc || image.src, image.alt, container);
        };
        container.onclick = openViewer;
        container.onkeydown = event => {
            if (event.key === "Enter" || event.key === " ") openViewer(event);
        };
        image.addEventListener("error", () => {
            clearProductImageZoom(container);
            renderImageFallback(container, categoryName);
        }, { once: true });
        container.appendChild(image);
        return;
    }
    renderImageFallback(container, categoryName);
}

function createProductCard(product, productPath = "product.html") {
    const card = document.createElement("article");
    card.className = "product-card";

    const media = document.createElement("div");
    media.className = "product-card-media";
    const image = document.createElement("div");
    image.className = "product-image";
    populateProductImage(image, product.image_url, product.category?.name, product.name);

    const imageLabel = document.createElement("span");
    imageLabel.className = "product-media-label";
    imageLabel.textContent = window.pmT?.("PRODUCT") || "PRODUCT";

    const favorite = document.createElement("button");
    favorite.className = "favorite-toggle";
    favorite.type = "button";
    favorite.textContent = "♡";
    favorite.setAttribute("aria-label", window.pmT?.("Add to favorites") || "Add to favorites");
    favorite.setAttribute("aria-pressed", "false");

    const favoriteKey = String(product.product_id);
    const isFavorite = window.pmFavoriteIds?.has(favoriteKey) || false;
    if (isFavorite) {
        favorite.textContent = "♥";
        favorite.setAttribute("aria-pressed", "true");
        favorite.setAttribute("aria-label", window.pmT?.("Remove favorite") || "Remove favorite");
    }

    favorite.addEventListener("click", async () => {
        favorite.disabled = true;
        try {
            const removing = favorite.getAttribute("aria-pressed") === "true";
            if (removing) await PriceMatchAPI.removeFavorite(product.product_id);
            else await PriceMatchAPI.addFavorite(product.product_id);

            favorite.setAttribute("aria-pressed", String(!removing));
            favorite.textContent = removing ? "♡" : "♥";
            window.pmFavoriteIds?.[removing ? "delete" : "add"](favoriteKey);
            favorite.setAttribute("aria-label", window.pmT?.(removing ? "Add to favorites" : "Remove favorite") || (removing ? "Add to favorites" : "Remove favorite"));

            if (document.body.dataset.favoritesPage === "true" && removing) {
                card.remove();
                if (!document.querySelector("#productGrid")?.children.length) {
                    const empty = document.getElementById("emptyState");
                    if (empty) empty.hidden = false;
                }
            }
        } catch (error) {
            if (error.code === "auth_required" || error.code === "auth_unavailable") {
                document.dispatchEvent(new CustomEvent("pm:auth-required", { detail: { reason: error.code } }));
            } else {
                window.alert(window.pmT?.(error.message) || window.pmT?.("Favorite could not be updated. Please try again.") || "Favorite could not be updated. Please try again.");
            }
        } finally {
            favorite.disabled = false;
        }
    });

    media.append(image, imageLabel, favorite);

    const details = document.createElement("div");
    details.className = "product-details";

    const category = document.createElement("span");
    category.className = "product-category api-source-text";
    category.textContent = product.category?.name || (window.pmT?.("Product") || "Product");

    const name = document.createElement("h3");
    name.className = "api-source-text";
    name.textContent = product.name || (window.pmT?.("Unnamed product") || "Unnamed product");

    const brand = document.createElement("p");
    brand.className = "product-brand api-source-text";
    brand.textContent = product.brand?.name
        ? (window.pmT?.("Brand: ") || "Brand: ") + product.brand.name
        : (window.pmT?.("Brand not specified") || "Brand not specified");

    const attributes = document.createElement("div");
    attributes.className = "product-attributes product-attributes-compact";
    [
        product.model && (window.pmT?.("Model: ") || "Model: ") + product.model,
        product.variant && (window.pmT?.("Variant: ") || "Variant: ") + product.variant
    ].filter(Boolean).forEach(value => {
        const attribute = document.createElement("span");
        attribute.textContent = value;
        attributes.appendChild(attribute);
    });

    const pricePanel = document.createElement("div");
    pricePanel.className = "product-card-price";
    const priceLabel = document.createElement("span");
    priceLabel.className = "product-price-label";
    priceLabel.textContent = window.pmT?.("Latest recorded price") || "Latest recorded price";
    const price = document.createElement("strong");
    price.className = "product-price-value";
    price.textContent = formatPrice(product.lowest_price, product.currency);
    pricePanel.append(priceLabel, price);

    const count = document.createElement("div");
    count.className = "product-card-counts";
    const offerCount = Number(product.offer_count) || 0;
    const retailerCount = Number(product.retailer_count) || 0;
    const offerWord = offerCount === 1 ? " offer" : " offers";
    const sellerWord = retailerCount === 1 ? " seller" : " sellers";
    count.textContent = offerCount + (window.pmT?.(offerWord) || offerWord) + (window.pmT?.(" from ") || " from ") +
        retailerCount + (window.pmT?.(sellerWord) || sellerWord);

    const link = document.createElement("a");
    link.className = "compare-button";
    link.href = productPath + "?id=" + encodeURIComponent(product.product_id);
    const linkText = document.createElement("span");
    linkText.textContent = window.pmT?.("Compare sellers →") || "Compare sellers →";
    const linkArrow = document.createElement("span");
    linkArrow.className = "compare-button-arrow";
    linkArrow.setAttribute("aria-hidden", "true");
    linkArrow.textContent = "↗";
    link.append(linkText, linkArrow);

    details.append(category, name, brand);
    if (attributes.childElementCount) details.appendChild(attributes);
    details.append(pricePanel, count, link);
    card.append(media, details);
    return card;
}

function createOfferCard(offer) {
    const card = document.createElement("article");
    card.className = offer.is_lowest ? "offer-card cheapest-offer" : "offer-card";

    const store = document.createElement("div");
    store.className = "offer-store";

    const icon = document.createElement("div");
    icon.className = "store-icon";
    icon.setAttribute("aria-hidden", "true");
    const retailerName = offer.retailer?.name || "Retailer";
    const retailerInitial = document.createElement("span");
    retailerInitial.className = "retailer-logo-fallback";
    retailerInitial.textContent = retailerName.trim().charAt(0).toLocaleUpperCase() || "•";
    icon.appendChild(retailerInitial);

    const logoUrl = offer.retailer?.logo_url;
    if (logoUrl) {
        try {
            const safeLogoUrl = new URL(logoUrl, window.location.href);
            if (safeLogoUrl.protocol === "https:" || safeLogoUrl.protocol === "http:") {
                const logo = document.createElement("img");
                logo.className = "retailer-logo-image";
                logo.src = safeLogoUrl.toString();
                logo.alt = retailerName + " logo";
                logo.loading = "lazy";
                logo.decoding = "async";
                logo.addEventListener("load", () => { retailerInitial.hidden = true; }, { once: true });
                logo.addEventListener("error", () => { logo.remove(); retailerInitial.hidden = false; }, { once: true });
                icon.appendChild(logo);
            }
        } catch {
            // Invalid logo URLs leave the retailer initial visible.
        }
    }

    const details = document.createElement("div");
    details.className = "offer-store-copy";
    const name = document.createElement("h3");
    name.className = "api-source-text";
    name.textContent = retailerName;

    details.appendChild(name);
    store.append(icon, details);

    const offerDetails = document.createElement("div");
    offerDetails.className = "offer-details";

    const badge = document.createElement("span");
    badge.className = "offer-badge";
    const badgeKey = offer.is_lowest ? "LOWEST RECORDED" : "RECORDED OFFER";
    badge.textContent = window.pmT?.(badgeKey) || badgeKey;

    const price = document.createElement("strong");
    price.className = "offer-price";
    price.textContent = formatPrice(offer.price, offer.currency);
    offerDetails.append(badge, price);

    if (offer.product_url) {
        try {
            const url = new URL(offer.product_url, window.location.href);
            if (url.protocol === "http:" || url.protocol === "https:") {
                const link = document.createElement("a");
                link.className = "visit-store-button";
                link.href = url.toString();
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                link.textContent = window.pmT?.("Visit retailer") || "Visit retailer";
                offerDetails.appendChild(link);
            }
        } catch {
            // Skip malformed source links.
        }
    }

    card.append(store, offerDetails);
    return card;
}

// Shared price-saving calculation for every product card across Fiyatto.
const pmSavingsCache = new Map();
const pmSavingsTargets = new WeakMap();
let pmSavingsObserver = null;

window.pmCalculateSavings = function (offers) {
    const byRetailer = new Map();

    (Array.isArray(offers) ? offers : []).forEach(offer => {
        const amount = Number(offer.price);
        if (!Number.isFinite(amount) || amount <= 0 || offer.in_stock === false) return;

        const currency = /^[A-Z]{3}$/.test(offer.currency || "") ? offer.currency : "TRY";
        const retailerName = String(offer.retailer?.name || "Retailer").trim();
        const retailerKey = String(offer.retailer?.retailer_id || retailerName.toLowerCase());
        const key = currency + ":" + retailerKey;
        const current = byRetailer.get(key);

        if (!current || amount < current.amount) {
            byRetailer.set(key, { amount, currency, retailerName });
        }
    });

    const comparable = Array.from(byRetailer.values()).sort((a, b) => a.amount - b.amount);
    if (comparable.length < 2 || comparable[1].currency !== comparable[0].currency) return null;

    const cheapest = comparable[0];
    const nextCheapest = comparable[1];
    const saved = nextCheapest.amount - cheapest.amount;
    if (!(saved > 0)) return null;

    return {
        amount: saved,
        percentage: (saved / nextCheapest.amount) * 100,
        currency: cheapest.currency,
        nextRetailer: nextCheapest.retailerName
    };
};

window.pmGetSavings = function (product) {
    if (!product || product.product_id === null || product.product_id === undefined) return Promise.resolve(null);
    const id = String(product.product_id);
    if (!pmSavingsCache.has(id)) {
        const request = Number(product.retailer_count) < 2
            ? Promise.resolve(null)
            : PriceMatchAPI.offers(product.product_id)
                .then(window.pmCalculateSavings)
                .catch(() => null);
        pmSavingsCache.set(id, request);
    }
    return pmSavingsCache.get(id);
};

window.pmLoadSavingsBadge = function (media, product) {
    if (!media || !product) return;
    window.pmGetSavings(product).then(saving => {
        if (!saving || !media.isConnected || media.querySelector(".home-savings-badge")) return;

        const badge = document.createElement("span");
        badge.className = "home-savings-badge";
        const value = window.pmFormatPrice?.(saving.amount, saving.currency) ||
            saving.amount.toFixed(2) + " " + saving.currency;
        badge.textContent = (window.pmT?.("SAVE") || "SAVE") + " " +
            value + " · " + saving.percentage.toFixed(1) + "%";
        badge.title = (window.pmT?.("Compared with the next-lowest retailer using latest recorded prices.") ||
            "Compared with the next-lowest retailer using latest recorded prices.") +
            " " + saving.nextRetailer;
        badge.setAttribute("aria-label", badge.title + ": " + badge.textContent);
        media.appendChild(badge);
    });
};

try {
    if ("IntersectionObserver" in window) {
        pmSavingsObserver = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (!entry.target.isConnected) {
                    pmSavingsObserver.unobserve(entry.target);
                    return;
                }
                if (!entry.isIntersecting) return;
                pmSavingsObserver.unobserve(entry.target);
                const product = pmSavingsTargets.get(entry.target);
                if (product) window.pmLoadSavingsBadge(entry.target, product);
            });
        }, { rootMargin: "40px 0px" });
    }
} catch {
    pmSavingsObserver = null;
}

window.pmAttachSavingsBadge = function (media, product) {
    if (!media || !product || Number(product.retailer_count) < 2) return;
    if (media.querySelector(".home-savings-badge")) return;

    if (pmSavingsObserver) {
        pmSavingsTargets.set(media, product);
        pmSavingsObserver.observe(media);
    } else {
        window.pmLoadSavingsBadge(media, product);
    }
};

function financialFirst(record, keys) {
    for (const key of keys) {
        const value = record?.[key];
        if (value !== undefined && value !== null && value !== "") return value;
    }
    return null;
}

function financialText(value) {
    if (value === null || value === undefined || value === "") return "";
    if (typeof value === "object") {
        return String(value.name || value.display_name || value.provider_name || value.service_name ||
            value.label || value.title || value.description || value.value || "");
    }
    return String(value);
}

function normalizeFinancialRecord(record, source = "catalog") {
    const amountValue = financialFirst(record, [
        "recorded_price", "recorded_fee", "recorded_amount", "fee_amount", "service_fee", "annual_fee",
        "premium", "observed_price", "observed_fee", "current_price", "current_fee", "latest_price", "latest_fee", "price_value", "fee_value", "price", "fee",
        "amount_value", "amount", "observation_value", "value"
    ]);
    const price = amountValue && typeof amountValue === "object"
        ? financialFirst(amountValue, ["amount", "fee", "price", "value", "total"])
        : amountValue;
    const currency = financialFirst(record, ["currency", "currency_code"]) ||
        (amountValue && typeof amountValue === "object" ? financialFirst(amountValue, ["currency", "currency_code"]) : null) ||
        "TRY";
    const category = financialFirst(record, ["category", "service_category", "financial_category"]);
    const categoryId = financialFirst(record, [
        "category_id", "service_category_id", "financial_category_id", "categoryId"
    ]) ?? (category && typeof category === "object"
        ? financialFirst(category, ["category_id", "id"])
        : null);
    const categoryName = typeof category === "string"
        ? category
        : financialText(category) || financialText(financialFirst(record, ["category_name", "service_category_name"]));
    return {
        _financialRecord: true,
        source,
        raw: record,
        recordId: financialFirst(record, ["record_id", "service_id", "catalog_id", "id"]),
        provider: financialText(financialFirst(record, [
            "provider", "provider_name", "institution", "institution_name",
            "financial_institution", "bank", "bank_name", "insurer", "insurer_name",
            "company", "company_name", "retailer", "retailer_name", "source_name"
        ])),
        serviceName: financialText(financialFirst(record, [
            "service_name", "service_label", "fee_name", "service", "service_type", "fee_type", "fee_description", "name", "title",
            "product_name", "item_name", "listing_name", "description"
        ])),
        price,
        currency: String(currency),
        variant: financialText(financialFirst(record, [
            "variant", "variant_name", "service_variant", "fee_variant", "fee_type", "fee_period", "period", "plan",
            "plan_name", "coverage", "coverage_type", "account_type", "card_type", "card_role",
            "transaction_type", "payment_type", "details"
        ])),
        observationDate: financialText(financialFirst(record, [
            "observation_date", "observed_at", "observed_on", "observation_timestamp", "recorded_at", "price_date",
            "last_updated", "updated_at", "scraped_at", "date"
        ])),
        categoryId: categoryId === null || categoryId === undefined ? null : String(categoryId),
        categoryName
    };
}

function formatFinancialObservationDate(value) {
    if (!value) return window.pmT?.("Not recorded") || "Not recorded";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    const language = document.documentElement.lang || "en";
    const locale = language === "tr" ? "tr-TR" : language === "ar" ? "ar" : "en-GB";
    return new Intl.DateTimeFormat(locale, { year: "numeric", month: "short", day: "numeric" }).format(date);
}

window.pmNormalizeFinancialRecord = normalizeFinancialRecord;

window.pmCreateFinancialRecordCard = function (record) {
    const item = record?._financialRecord ? record : normalizeFinancialRecord(record);
    const card = document.createElement("article");
    card.className = "financial-record-card";

    const heading = document.createElement("div");
    heading.className = "financial-record-heading";

    const providerLabel = document.createElement("span");
    providerLabel.className = "financial-record-label";
    providerLabel.textContent = window.pmT?.("Provider") || "Provider";

    const provider = document.createElement("strong");
    provider.className = "financial-record-provider api-source-text";
    provider.textContent = item.provider || (window.pmT?.("Provider not specified") || "Provider not specified");
    heading.append(providerLabel, provider);

    const service = document.createElement("h3");
    service.className = "financial-record-service api-source-text";
    service.textContent = item.serviceName || (window.pmT?.("Financial service") || "Financial service");

    const fee = document.createElement("div");
    fee.className = "financial-record-fee";
    const feeLabel = document.createElement("span");
    feeLabel.className = "financial-record-label";
    feeLabel.textContent = window.pmT?.("RECORDED PRICE / FEE") || "RECORDED PRICE / FEE";
    const feeValue = document.createElement("strong");
    feeValue.className = "financial-record-price";
    feeValue.textContent = formatPrice(item.price, item.currency);
    fee.append(feeLabel, feeValue);

    card.append(heading, service, fee);
    return card;
};
