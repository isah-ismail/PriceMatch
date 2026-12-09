function formatPrice(price, currency = "TRY") {
    if (typeof window.pmFormatPrice === "function") return window.pmFormatPrice(price, currency);
    if (price === null || price === undefined || price === "") return "Price unavailable";
    const amount = Number(price);
    if (!Number.isFinite(amount)) return String(price);
    const currencyCode = /^[A-Z]{3}$/.test(currency) ? currency : "TRY";
    return new Intl.NumberFormat("tr-TR", { style: "currency", currency: currencyCode, maximumFractionDigits: 2 }).format(amount);
}

function getCategoryPlaceholder(categoryName) {
    const category = (categoryName || "").toLocaleLowerCase("tr-TR");
    if (category.includes("elect")) return "💻";
    if (category.includes("gaming")) return "🎮";
    if (category.includes("fashion")) return "👟";
    if (category.includes("home")) return "🏠";
    return "🛍️";
}

function populateProductImage(container, imageUrl, categoryName, altText) {
    container.replaceChildren();
    if (imageUrl) {
        const image = document.createElement("img");
        image.src = imageUrl;
        image.alt = altText || "Product image";
        image.loading = "lazy";
        container.appendChild(image);
        return;
    }
    const placeholder = document.createElement("span");
    placeholder.className = "image-placeholder";
    placeholder.setAttribute("aria-hidden", "true");
    placeholder.textContent = getCategoryPlaceholder(categoryName);
    container.appendChild(placeholder);
}

function createProductCard(product) {
    const card = document.createElement("article");
    card.className = "product-card";
    const image = document.createElement("div");
    image.className = "product-image";
    populateProductImage(image, product.image_url, product.category?.name, product.name);

    const details = document.createElement("div");
    details.className = "product-details";
    const favorite = document.createElement("button");
    favorite.className = "favorite-toggle";
    favorite.type = "button";
    favorite.textContent = "♡";
    favorite.setAttribute("aria-label", window.pmT?.("Add to favorites") || "Add to favorites");
    favorite.setAttribute("aria-pressed", "false");
    if (window.pmFavoriteIds?.has(String(product.product_id))) {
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
            window.pmFavoriteIds?.[removing ? "delete" : "add"](String(product.product_id));
            favorite.setAttribute("aria-label", window.pmT?.(removing ? "Add to favorites" : "Remove favorite") || (removing ? "Add to favorites" : "Remove favorite"));
            if (document.body.dataset.favoritesPage === "true" && removing) {
                card.remove();
                if (!productGrid?.children.length && emptyState) emptyState.hidden = false;
            }
        } catch (error) {
            window.alert(window.pmT?.(error.message) || window.pmT?.("Favorite could not be updated. Please try again.") || "Favorite could not be updated. Please try again.");
        } finally { favorite.disabled = false; }
    });
    const category = document.createElement("span");
    category.className = "product-category api-source-text";
    category.textContent = product.category?.name || (window.pmT?.("Product") || "Product");
    const name = document.createElement("h3");
    name.className = "api-source-text";
    name.textContent = product.name || (window.pmT?.("Unnamed product") || "Unnamed product");
    const brand = document.createElement("p");
    brand.className = "product-brand api-source-text";
    brand.textContent = product.brand?.name ? (window.pmT?.("Brand: ") || "Brand: ") + product.brand.name : (window.pmT?.("Brand not specified") || "Brand not specified");

    const attributes = document.createElement("div");
    attributes.className = "product-attributes product-attributes-compact";
    [product.model && (window.pmT?.("Model: ") || "Model: ") + product.model, product.variant && (window.pmT?.("Variant: ") || "Variant: ") + product.variant]
        .filter(Boolean).forEach(value => {
            const attribute = document.createElement("span");
            attribute.textContent = value;
            attributes.appendChild(attribute);
        });

    const price = document.createElement("div");
    price.className = "product-price";
    const label = document.createElement("span");
    label.textContent = window.pmT?.("Latest recorded price") || "Latest recorded price";
    const value = document.createElement("strong");
    value.textContent = formatPrice(product.lowest_price, product.currency);
    price.append(label, value);

    const storeCount = document.createElement("p");
    storeCount.className = "store-count";
    const offerWord = Number(product.offer_count) === 1 ? " offer" : " offers";
    const sellerWord = Number(product.retailer_count) === 1 ? " seller" : " sellers";
    storeCount.textContent = (Number(product.offer_count) || 0) + (window.pmT?.(offerWord) || offerWord) +
        (window.pmT?.(" from ") || " from ") + (Number(product.retailer_count) || 0) + (window.pmT?.(sellerWord) || sellerWord);

    const link = document.createElement("a");
    link.className = "compare-button";
    link.href = "product.html?id=" + encodeURIComponent(product.product_id);
    link.textContent = window.pmT?.("Compare sellers →") || "Compare sellers →";

    details.append(favorite, category, name, brand);
    if (attributes.childElementCount) details.appendChild(attributes);
    details.append(price, storeCount, link);
    card.append(image, details);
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
    icon.textContent = "🏬";

    const details = document.createElement("div");
    const name = document.createElement("h3");
    name.className = "api-source-text";
    name.textContent = offer.retailer?.name || "Retailer";
    const description = document.createElement("p");
    description.textContent = window.pmT?.(offer.in_stock === true ? "Availability confirmed" : offer.in_stock === false ? "Out of stock" : "Availability unknown") || (offer.in_stock === true ? "Availability confirmed" : offer.in_stock === false ? "Out of stock" : "Availability unknown");
    details.append(name, description);
    store.append(icon, details);

    const offerDetails = document.createElement("div");
    offerDetails.className = "offer-details";
    const badge = document.createElement("span");
    badge.className = "offer-badge";
    badge.textContent = window.pmT?.(offer.is_lowest ? "LOWEST RECORDED" : "RECORDED OFFER") || (offer.is_lowest ? "LOWEST RECORDED" : "RECORDED OFFER");
    const price = document.createElement("strong");
    price.className = "offer-price";
    price.textContent = formatPrice(offer.price, offer.currency);
    offerDetails.append(badge, price);

    const observed = offer.price_date || offer.last_updated;
    if (observed || offer.price_source) {
        const source = document.createElement("small");
        source.className = "offer-source";
        const date = observed ? new Date(observed) : null;
        const dateLabel = date && !Number.isNaN(date.valueOf())
            ? (window.pmT?.("Recorded ") || "Recorded ") + new Intl.DateTimeFormat(window.pmLanguage?.() === "ar" ? "ar" : window.pmLanguage?.() === "en" ? "en-GB" : "tr-TR", { dateStyle: "medium" }).format(date)
            : "";
        source.textContent = [dateLabel, offer.price_source].filter(Boolean).join(" · ");
        offerDetails.appendChild(source);
    }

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
            // Skip malformed source links from the API response.
        }
    }

    card.append(store, offerDetails);
    return card;
}
