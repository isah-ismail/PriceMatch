const loadingState = document.getElementById("loadingState");
const errorState = document.getElementById("errorState");
const errorMessage = document.getElementById("errorMessage");
const retryButton = document.getElementById("retryButton");
const productContent = document.getElementById("productContent");
const offerList = document.getElementById("offerList");
const offerSort = document.getElementById("offerSort");
const noOffersState = document.getElementById("noOffersState");
let loadedProduct = null;

function getValidPrice(value) {
    if (value === null || value === undefined) return null;
    if (typeof value === "string" && value.trim() === "") return null;

    const price = Number(value);
    return Number.isFinite(price) && price >= 0 ? price : null;
}

function showError(message) {
    loadingState.hidden = true;
    productContent.hidden = true;
    errorState.hidden = false;
    if (errorMessage) errorMessage.textContent = message;
}

function displayOffers(product) {
    offerList.replaceChildren();
    const offers = [...(product.offers || [])];
    offers.sort((a, b) => {
        const aPrice = getValidPrice(a.price);
        const bPrice = getValidPrice(b.price);
        const aValid = aPrice !== null;
        const bValid = bPrice !== null;
        if (!aValid && !bValid) return 0;
        if (!aValid) return 1;
        if (!bValid) return -1;
        return offerSort.value === "high" ? bPrice - aPrice : aPrice - bPrice;
    });

    noOffersState.hidden = offers.length > 0;
    document.getElementById("offerCount").textContent = offers.length + " " + (window.pmT?.("retailer offers found") || "retailer offers found");
    const validPrices = offers
        .map(offer => getValidPrice(offer.price))
        .filter(price => price !== null);
    const lowestPrice = validPrices.length ? Math.min(...validPrices) : null;
    offers.forEach(offer => {
        const offerPrice = getValidPrice(offer.price);
        const markedOffer = {
            ...offer,
            is_lowest: lowestPrice !== null && offerPrice !== null && offerPrice === lowestPrice
        };
        offerList.appendChild(createOfferCard(markedOffer));
    });
}

function updateProductSummary(product) {
    const offers = product.offers || [];
    const prices = offers
        .map(offer => getValidPrice(offer.price))
        .filter(price => price !== null);
    const productPrice = getValidPrice(product.lowest_price);
    const lowestPrice = prices.length ? Math.min(...prices) : productPrice;
    const retailerIds = new Set(offers.map(offer => offer.retailer?.retailer_id || offer.retailer?.name).filter(Boolean));
    const retailerCount = retailerIds.size || Number(product.retailer_count) || 0;
    const offerCount = offers.length || Number(product.offer_count) || 0;

    const bestPrice = document.getElementById("productBestPrice");
    const retailers = document.getElementById("productRetailerCount");
    const offerTotal = document.getElementById("productOfferCount");
    if (bestPrice) bestPrice.textContent = formatPrice(lowestPrice, product.currency || "TRY");
    if (retailers) retailers.textContent = String(retailerCount);
    if (offerTotal) offerTotal.textContent = String(offerCount);
}

function renderProduct(product) {
    const productImage = document.getElementById("productImage");
    populateProductImage(productImage, product.image_url, product.category?.name, product.name);

    const categoryLabel = document.getElementById("productCategory");
    categoryLabel.classList.add("api-source-text");
    categoryLabel.textContent = product.category?.name || (window.pmT?.("Product") || "Product");

    const productName = document.getElementById("productName");
    productName.classList.add("api-source-text");
    productName.textContent = product.name || (window.pmT?.("Unnamed product") || "Unnamed product");

    document.getElementById("productBrand").textContent = product.brand?.name
        ? (window.pmT?.("Brand: ") || "Brand: ") + product.brand.name
        : (window.pmT?.("Brand not specified") || "Brand not specified");

    const attributes = document.getElementById("productAttributes");
    attributes.replaceChildren();
    [["Category", product.category?.name], ["Model", product.model], ["Variant", product.variant]]
        .filter(([, value]) => value)
        .forEach(([label, value]) => {
            const attribute = document.createElement("span");
            attribute.textContent = (window.pmT?.(label) || label) + ": " + value;
            attributes.appendChild(attribute);
        });

    updateProductSummary(product);
    displayOffers(product);

    let favoriteButton = document.getElementById("productFavorite");
    if (!favoriteButton) {
        favoriteButton = document.createElement("button");
        favoriteButton.id = "productFavorite";
        favoriteButton.className = "favorite-toggle product-favorite";
        favoriteButton.type = "button";
        favoriteButton.textContent = "♡";
        favoriteButton.addEventListener("click", async () => {
            favoriteButton.disabled = true;
            try {
                const removing = favoriteButton.getAttribute("aria-pressed") === "true";
                if (removing) await PriceMatchAPI.removeFavorite(product.product_id);
                else await PriceMatchAPI.addFavorite(product.product_id);
                window.pmFavoriteIds?.[removing ? "delete" : "add"](String(product.product_id));
                favoriteButton.setAttribute("aria-pressed", String(!removing));
                favoriteButton.textContent = removing ? "♡" : "♥";
                favoriteButton.setAttribute("aria-label", window.pmT(removing ? "Add to favorites" : "Remove favorite"));
            } catch (error) {
                if (error.code === "auth_required" || error.code === "auth_unavailable") {
                    document.dispatchEvent(new CustomEvent("pm:auth-required", { detail: { reason: error.code } }));
                } else {
                    window.alert(window.pmT(error.message) || window.pmT("Favorite could not be updated. Please try again."));
                }
            } finally {
                favoriteButton.disabled = false;
            }
        });
        document.querySelector(".comparison-product-info")?.appendChild(favoriteButton);
    }

    const isFavorite = window.pmFavoriteIds?.has(String(product.product_id)) || false;
    favoriteButton.setAttribute("aria-label", window.pmT(isFavorite ? "Remove favorite" : "Add to favorites"));
    favoriteButton.setAttribute("aria-pressed", String(isFavorite));
    favoriteButton.textContent = isFavorite ? "♥" : "♡";

    const alertButton = document.getElementById("priceAlertButton");
    if (alertButton && alertButton.dataset.bound !== "true") {
        alertButton.dataset.bound = "true";
        alertButton.addEventListener("click", () => {
            document.dispatchEvent(new CustomEvent("pm:open-alert-modal", { detail: { product } }));
        });
    }

    loadingState.hidden = true;
    errorState.hidden = true;
    productContent.hidden = false;
}

async function loadProduct() {
    loadingState.hidden = false;
    productContent.hidden = true;
    errorState.hidden = true;

    const productId = new URLSearchParams(window.location.search).get("id");
    if (!productId) {
        showError(window.pmT?.("No product was selected. Return to the products page and choose a product.") || "No product was selected. Return to the products page and choose a product.");
        return;
    }

    try {
        const [product, offers, favoriteProducts] = await Promise.all([
            PriceMatchAPI.product(productId),
            PriceMatchAPI.offers(productId),
            PriceMatchAPI.favorites().catch(() => [])
        ]);
        window.pmFavoriteIds = new Set(favoriteProducts.map(item => String(item.product_id)));
        product.offers = offers;
        product.offer_count = offers.length;
        loadedProduct = product;
        renderProduct(product);
    } catch (error) {
        showError(window.pmT?.("We couldn't load this product.") || error.message);
    }
}

offerSort?.addEventListener("change", () => {
    if (loadedProduct) displayOffers(loadedProduct);
});
retryButton?.addEventListener("click", loadProduct);
loadProduct();
document.addEventListener("pm:auth-change", async event => {
    if (!loadedProduct) return;
    if (!event.detail?.user) {
        window.pmFavoriteIds = new Set();
        renderProduct(loadedProduct);
        return;
    }
    try {
        const favorites = await PriceMatchAPI.favorites();
        window.pmFavoriteIds = new Set(favorites.map(item => String(item.product_id)));
    } catch {
        window.pmFavoriteIds = new Set();
    }
    renderProduct(loadedProduct);
});

document.addEventListener("pm:language-change", () => {
    if (loadedProduct) renderProduct(loadedProduct);
});