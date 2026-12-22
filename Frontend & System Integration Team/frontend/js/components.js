function formatPrice(price, currency = "TRY") {
    if (typeof window.pmFormatPrice === "function") return window.pmFormatPrice(price, currency);
    if (price === null || price === undefined || price === "") return window.pmT?.("Price unavailable") || "Price unavailable";
    const amount = Number(price);
    if (!Number.isFinite(amount)) return String(price);
    const currencyCode = /^[A-Z]{3}$/.test(currency) ? currency : "TRY";
    return new Intl.NumberFormat("tr-TR", { style: "currency", currency: currencyCode, maximumFractionDigits: 2 }).format(amount);
}

function productPhotos(product) {
    const photos = [product.image_url, ...[product.images, product.image_urls].flatMap(v => Array.isArray(v) ? v : [])];
    return [...new Set(photos.flatMap(photo => {
        if (photo?.variant_id != null && String(photo.variant_id) !== String(product.variant_id)) return [];
        const src = typeof photo === "string" ? photo : photo?.image_url || photo?.url;
        if (!src?.trim?.()) return [];
        try {
            const url = new URL(src, location.href);
            return /^https?:$/.test(url.protocol) ? [url.href] : [];
        } catch { return []; }
    }))];
}

function labelFavorite(node) {
    const saved = node.getAttribute("aria-pressed") === "true";
    node.setAttribute("aria-label", pmT(saved ? "Remove from favorites" : "Add to favorites") + " · " + node.dataset.favoriteName);
}
document.addEventListener("pm:language-change", () => {
    document.querySelectorAll("[data-favorite-name]").forEach(labelFavorite);
});

let favoriteIds = new Set();
let favoriteSession = 0;
let favoritesLoading = false;
const pendingFavorites = new Set();

function syncFavoriteControls() {
    document.querySelectorAll("button[data-favorite]").forEach(syncFavoriteControl);
}

function syncFavoriteControl(button) {
    const key = button.dataset.favorite;
    button.setAttribute("aria-pressed", String(favoriteIds.has(key)));
    button.disabled = favoritesLoading || pendingFavorites.has(key);
    labelFavorite(button);
}

function setFavoriteProducts(products) {
    favoriteIds = new Set(products.map(product => String(product.product_id)));
    syncFavoriteControls();
}

async function refreshFavoriteControls() {
    const session = ++favoriteSession;
    const signedIn = PriceMatchAPI.isAuthenticated();
    pendingFavorites.clear();
    favoritesLoading = signedIn;
    setFavoriteProducts([]);
    if (!signedIn) return;

    try {
        const products = await PriceMatchAPI.favorites();
        if (session === favoriteSession) setFavoriteProducts(products);
    } catch {
        // Keep the save controls available if the favorites list could not be loaded.
    } finally {
        if (session === favoriteSession) {
            favoritesLoading = false;
            syncFavoriteControls();
        }
    }
}

if (document.body.dataset.favoritesPage !== "true") {
    document.addEventListener("pm:auth-change", refreshFavoriteControls);
    refreshFavoriteControls();
} else {
    document.addEventListener("pm:auth-change", () => {
        favoriteSession++;
        pendingFavorites.clear();
        setFavoriteProducts([]);
    });
}

function favoriteControl(product) {
    const key = String(product.product_id);
    const button = document.createElement("button");
    button.className = "save-item";
    button.type = "button";
    button.dataset.favorite = key;
    button.dataset.favoriteName = product.name;
    button.innerHTML = pmIcon("heart");
    syncFavoriteControl(button);

    button.onclick = async () => {
        if (favoritesLoading || pendingFavorites.has(key)) return;
        const session = favoriteSession;
        const removing = favoriteIds.has(key);
        pendingFavorites.add(key);
        syncFavoriteControls();
        try {
            if (removing) await PriceMatchAPI.removeFavorite(product.product_id);
            else await PriceMatchAPI.addFavorite(product.product_id);
            if (session !== favoriteSession) return;

            if (removing) favoriteIds.delete(key);
            else favoriteIds.add(key);
            if (!removing && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
                button.querySelector("svg")?.animate?.(
                    [{ transform:"scale(1)" }, { transform:"scale(1.15)" }, { transform:"scale(1)" }],
                    { duration:200, easing:"ease-out" }
                );
            }
            if (document.body.dataset.favoritesPage === "true" && removing) {
                const grid = document.getElementById("productGrid");
                grid.querySelectorAll("button[data-favorite]").forEach(control => {
                    if (control.dataset.favorite === key) control.closest("article")?.remove();
                });
                if (!grid.children.length) document.getElementById("emptyState").hidden = false;
            }
        } catch (error) {
            if (error.code === "auth_required" || error.code === "auth_unavailable") {
                document.dispatchEvent(new CustomEvent("pm:auth-required"));
            } else if (session === favoriteSession) {
                window.alert(pmT("Favorite could not be updated. Please try again."));
            }
        } finally {
            if (session === favoriteSession) {
                pendingFavorites.delete(key);
                syncFavoriteControls();
            }
        }
    };
    return button;
}

function createProductCard(product, productPath = "product.html") {
    const card = document.createElement("article");
    card.className = "shop-card";
    card.innerHTML = '<div class="shop-photo"></div><div class="shop-info"><span class="shop-category"></span><h3 dir="auto" class="api-source-text"></h3><p class="shop-brand api-source-text"></p></div>' +
        '<div class="shop-prices"><span></span><strong dir="auto"></strong><div class="shop-saving"></div></div><p class="shop-count"></p><a class="shop-compare"></a>';
    const media = card.querySelector(".shop-photo");
    const photos = productPhotos(product);
    const image = document.createElement("img");
    image.alt = product.name;
    image.loading = "lazy";
    image.decoding = "async";
    image.onerror = () => {
        if (photos.length) image.src = photos.shift();
        else media.textContent = pmT("No photo available");
    };
    media.append(image);
    image.onerror();
    card.append(favoriteControl(product));
    card.querySelector(".shop-category").textContent = pmCategoryName(product.category) || "";
    card.querySelector("h3").textContent = product.name || pmT("Unnamed product");
    card.querySelector(".shop-brand").textContent = product.brand?.name ? pmT("Brand: ") + product.brand.name : pmT("Brand not specified");
    card.querySelector(".shop-prices span").textContent = pmT("Lowest recorded price");
    card.querySelector(".shop-prices strong").textContent = formatPrice(product.lowest_price, product.currency);
    const offers = Number(product.offer_count) || 0, sellers = Number(product.retailer_count) || 0;
    card.querySelector(".shop-count").textContent = pmT("{offers} offers from {sellers} sellers")
        .replace("{offers}", offers).replace("{sellers}", sellers)
        .replace(/\b1 offers\b/, "1 offer").replace(/\b1 sellers\b/, "1 seller");
    const link = card.querySelector("a");
    link.href = productPath + "?id=" + encodeURIComponent(product.product_id);
    link.textContent = pmT("Compare sellers");
    link.setAttribute("aria-label", link.textContent + " · " + product.name);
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
const pendingSavingsBadges = [];
let activeSavingsBadges = 0;

function loadQueuedSavingsBadges() {
    while (activeSavingsBadges < 2 && pendingSavingsBadges.length) {
        const { media, product } = pendingSavingsBadges.shift();
        if (!media.isConnected) continue;
        activeSavingsBadges++;
        window.pmLoadSavingsBadge(media, product).finally(() => {
            activeSavingsBadges--;
            loadQueuedSavingsBadges();
        });
    }
}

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
    return window.pmGetSavings(product).then(saving => {
        const slot = media.closest(".shop-card")?.querySelector(".shop-saving");
        if (!slot || !saving || saving.currency !== product.currency) return;
        const label = document.createElement("span"), amount = document.createElement("strong");
        label.textContent = pmT("Potential savings") + " (" + saving.percentage.toFixed(1) + "%)";
        amount.textContent = formatPrice(saving.amount, saving.currency);
        amount.dir = "auto";
        slot.title = pmT("Compared with the next-lowest retailer using latest recorded prices.") + " " + saving.nextRetailer;
        slot.replaceChildren(label, amount);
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
                if (product) pendingSavingsBadges.push({ media: entry.target, product });
            });
            loadQueuedSavingsBadges();
        }, { rootMargin: "40px 0px" });
    }
} catch {
    pmSavingsObserver = null;
}

window.pmAttachSavingsBadge = function (media, product) {
    if (!media || !product || Number(product.retailer_count) < 2) return;


    if (pmSavingsObserver) {
        pmSavingsTargets.set(media, product);
        pmSavingsObserver.observe(media);
    } else {
        pendingSavingsBadges.push({ media, product });
        queueMicrotask(loadQueuedSavingsBadges);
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
