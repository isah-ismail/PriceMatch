const loadingState = document.getElementById("loadingState");
const errorState = document.getElementById("errorState");
const errorMessage = document.getElementById("errorMessage");
const retryButton = document.getElementById("retryButton");
const productContent = document.getElementById("productContent");
const offerList = document.getElementById("offerList");
const offerSort = document.getElementById("offerSort");
const noOffersState = document.getElementById("noOffersState");
const similarProductsSection = document.getElementById("similarProductsSection");
const similarProductsGrid = document.getElementById("similarProductsGrid");
const similarProductsViewport = document.getElementById("similarProductsViewport");
const similarProductsPrev = document.getElementById("similarProductsPrev");
const similarProductsNext = document.getElementById("similarProductsNext");
let loadedProduct = null;
let similarProducts = [];
let similarProductsGeneration = 0;
let similarCarouselIndex = 0;
let similarSwipeStartX = null;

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


function normalizeSimilarText(value) {
    return String(value || "")
        .toLowerCase()
        .replace(/[^\p{L}\p{N}]+/gu, " ")
        .trim();
}

function getSimilarFamilyToken(product) {
    const brandTokens = new Set(normalizeSimilarText(product.brand?.name).split(/\s+/).filter(Boolean));
    const ignored = new Set([
        "gb", "tb", "mb", "ml", "cm", "mm", "kg", "inch", "inches", "black", "white",
        "silver", "gray", "grey", "blue", "red", "green", "gold", "siyah", "beyaz",
        "mavi", "kirmizi", "yesil", "altin", "pro", "max", "plus", "ultra", "mini"
    ]);
    const tokens = normalizeSimilarText((product.name || "") + " " + (product.model || "")).split(/\s+/);
    return tokens.find(token =>
        token.length >= 2 &&
        !brandTokens.has(token) &&
        !ignored.has(token) &&
        !/^\d+$/.test(token) &&
        !/\d/.test(token)
    ) || "";
}

function renderSimilarProducts() {
    if (!similarProductsSection || !similarProductsGrid) return;
    const title = document.getElementById("similarProductsTitle");
    const eyebrow = document.getElementById("similarProductsEyebrow");
    const description = document.getElementById("similarProductsDescription");
    if (eyebrow) eyebrow.textContent = window.pmT?.("DISCOVER SIMILAR PRODUCTS") || "DISCOVER SIMILAR PRODUCTS";
    if (title) title.textContent = window.pmT?.("Similar products") || "Similar products";
    if (description) description.textContent = window.pmT?.("Compare similar products from the same brand and category.") ||
        "Compare similar products from the same brand and category.";
    similarProductsPrev?.setAttribute("aria-label", window.pmT?.("Previous similar products") || "Previous similar products");
    similarProductsNext?.setAttribute("aria-label", window.pmT?.("Next similar products") || "Next similar products");

    similarProductsGrid.replaceChildren();
    similarCarouselIndex = 0;
    similarProductsSection.hidden = similarProducts.length === 0;
    similarProducts.forEach(product => {
        const card = createProductCard(product, "product.html");
        similarProductsGrid.appendChild(card);
        window.pmAttachSavingsBadge?.(card.querySelector(".product-card-media"), product);
    });
    requestAnimationFrame(updateSimilarCarousel);
}

function similarVisibleCount() {
    if (window.innerWidth <= 480) return 1;
    if (window.innerWidth <= 900) return 2;
    return 3;
}

function updateSimilarCarousel() {
    if (!similarProductsGrid) return;
    const cards = Array.from(similarProductsGrid.children);
    const visible = similarVisibleCount();
    const maxIndex = Math.max(0, cards.length - visible);
    similarCarouselIndex = Math.max(0, Math.min(similarCarouselIndex, maxIndex));

    cards.forEach(card => { card.dir = document.documentElement.dir || "ltr"; });
    const firstCard = cards[0];
    const cardWidth = firstCard ? firstCard.getBoundingClientRect().width : 0;
    const styles = getComputedStyle(similarProductsGrid);
    const gap = parseFloat(styles.columnGap || styles.gap) || 0;
    const offset = similarCarouselIndex * (cardWidth + gap);
    similarProductsGrid.style.transform = "translate3d(" +
        (document.documentElement.dir === "rtl" ? offset : -offset) + "px,0,0)";

    const hasOverflow = cards.length > visible;
    if (similarProductsPrev) {
        similarProductsPrev.hidden = !hasOverflow;
        similarProductsPrev.disabled = !hasOverflow || similarCarouselIndex === 0;
        similarProductsPrev.setAttribute("aria-disabled", String(similarProductsPrev.disabled));
    }
    if (similarProductsNext) {
        similarProductsNext.hidden = !hasOverflow;
        similarProductsNext.disabled = !hasOverflow || similarCarouselIndex >= maxIndex;
        similarProductsNext.setAttribute("aria-disabled", String(similarProductsNext.disabled));
    }
}

function moveSimilarCarousel(direction) {
    const maxIndex = Math.max(0, similarProductsGrid.children.length - similarVisibleCount());
    similarCarouselIndex = Math.max(0, Math.min(similarCarouselIndex + direction, maxIndex));
    updateSimilarCarousel();
}

function connectSimilarCarousel() {
    similarProductsPrev?.addEventListener("click", () => moveSimilarCarousel(-1));
    similarProductsNext?.addEventListener("click", () => moveSimilarCarousel(1));
    similarProductsViewport?.addEventListener("touchstart", event => {
        similarSwipeStartX = event.changedTouches?.[0]?.clientX ?? null;
    }, { passive:true });
    similarProductsViewport?.addEventListener("touchend", event => {
        const endX = event.changedTouches?.[0]?.clientX;
        if (similarSwipeStartX !== null && Number.isFinite(endX)) {
            const distance = endX - similarSwipeStartX;
            if (Math.abs(distance) > 42) moveSimilarCarousel(distance > 0 ? -1 : 1);
        }
        similarSwipeStartX = null;
    }, { passive:true });
    window.addEventListener("resize", updateSimilarCarousel);
}

function isSimilarCategory(product, currentProduct) {
    const currentId = currentProduct.category?.category_id ?? currentProduct.category?.id;
    const currentParentId = currentProduct.category?.parent_category_id;
    const candidateId = product.category?.category_id ?? product.category?.id;
    const candidateParentId = product.category?.parent_category_id;

    if (currentId !== null && currentId !== undefined && candidateId !== null && candidateId !== undefined) {
        if (String(currentId) === String(candidateId)) return true;
        if (currentParentId !== null && currentParentId !== undefined &&
            candidateParentId !== null && candidateParentId !== undefined &&
            String(currentParentId) === String(candidateParentId)) return true;
        if (currentId !== null && currentId !== undefined &&
            candidateParentId !== null && candidateParentId !== undefined &&
            String(currentId) === String(candidateParentId)) return true;
        if (currentParentId !== null && currentParentId !== undefined &&
            String(currentParentId) === String(candidateId)) return true;
        return false;
    }

    const currentName = normalizeSimilarText(currentProduct.category?.name);
    const candidateName = normalizeSimilarText(product.category?.name);
    return !currentName || !candidateName || currentName === candidateName;
}

function isSimilarBrand(product, currentProduct) {
    const currentId = currentProduct.brand?.brand_id ?? currentProduct.brand?.id;
    const candidateId = product.brand?.brand_id ?? product.brand?.id;
    if (currentId !== null && currentId !== undefined && candidateId !== null && candidateId !== undefined) {
        return String(currentId) === String(candidateId);
    }

    const currentName = normalizeSimilarText(currentProduct.brand?.name);
    const candidateName = normalizeSimilarText(product.brand?.name);
    return !currentName || !candidateName || currentName === candidateName;
}

async function loadSimilarProducts(product) {
    const generation = ++similarProductsGeneration;
    similarProducts = [];
    renderSimilarProducts();

    const brandName = product.brand?.name || "";
    const familyToken = getSimilarFamilyToken(product);
    const query = [brandName, familyToken].filter(Boolean).join(" ").trim();
    if (!query) return;

    try {
        const result = await PriceMatchAPI.search({
            query,
            categoryId: product.category?.parent_category_id ?? product.category?.category_id ?? product.category?.id ?? "",
            limit: 100,
            offset: 0,
            sort: "relevance"
        });
        if (generation !== similarProductsGeneration) return;

        const currentId = String(product.product_id);
        const familyTokens = new Set(normalizeSimilarText(familyToken).split(/\s+/).filter(Boolean));
        const seen = new Set([currentId]);
        similarProducts = (result.products || []).filter(candidate => {
            const id = String(candidate.product_id);
            if (!candidate.product_id || seen.has(id) || !PriceMatchAPI.hasRecordedPrice(candidate) ||
                !isSimilarCategory(candidate, product) || !isSimilarBrand(candidate, product)) return false;
            const candidateText = normalizeSimilarText((candidate.name || "") + " " + (candidate.model || ""));
            if (familyTokens.size && !Array.from(familyTokens).some(token => candidateText.split(/\s+/).includes(token))) return false;
            seen.add(id);
            return true;
        }).slice(0, 6);

        renderSimilarProducts();
    } catch {
        if (generation === similarProductsGeneration) {
            similarProducts = [];
            renderSimilarProducts();
        }
    }
}

function updateReviewGate() {
    const button = document.getElementById("reviewWriteButton");
    if (!button) return;
    const signedIn = PriceMatchAPI.isAuthenticated();
    const label = signedIn ? "Write a review" : "Sign in to write a review";
    button.textContent = window.pmT?.(label) || label;
    button.setAttribute("aria-label", window.pmT?.(label) || label);
}

function connectReviewGate() {
    const button = document.getElementById("reviewWriteButton");
    const note = document.getElementById("reviewSubmissionNote");
    if (!button || button.dataset.bound === "true") return;
    button.dataset.bound = "true";
    button.addEventListener("click", () => {
        if (!PriceMatchAPI.isAuthenticated()) {
            document.dispatchEvent(new CustomEvent("pm:auth-required", { detail: { reason: "review" } }));
            return;
        }
        if (note) {
            note.textContent = window.pmT?.("Review posting isn't available yet.") || "Review posting isn't available yet.";
            note.hidden = false;
        }
    });
    updateReviewGate();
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
    renderSimilarProducts();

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

    const shareButton = document.getElementById("productShare");
    const shareStatus = document.getElementById("productShareStatus");
    if (shareButton) {
        const shareLabel = window.pmT?.("Share product") || "Share product";
        shareButton.setAttribute("aria-label", shareLabel);
        shareButton.title = shareLabel;
    }
    if (shareButton && shareButton.dataset.bound !== "true") {
        shareButton.dataset.bound = "true";
        shareButton.addEventListener("click", async () => {
            const url = window.location.href;
            const title = loadedProduct?.name || document.getElementById("productName")?.textContent || "Fiyatto";
            if (shareStatus) shareStatus.hidden = true;
            try {
                if (navigator.share) {
                    await navigator.share({ title, url });
                    return;
                }
                if (navigator.clipboard?.writeText) {
                    await navigator.clipboard.writeText(url);
                    if (shareStatus) {
                        shareStatus.textContent = window.pmT?.("Product link copied.") || "Product link copied.";
                        shareStatus.hidden = false;
                    }
                    return;
                }
                window.prompt(window.pmT?.("Copy this product link") || "Copy this product link", url);
            } catch (error) {
                if (error.name === "AbortError") return;
                try {
                    await navigator.clipboard.writeText(url);
                    if (shareStatus) {
                        shareStatus.textContent = window.pmT?.("Product link copied.") || "Product link copied.";
                        shareStatus.hidden = false;
                    }
                } catch {
                    window.prompt(window.pmT?.("Copy this product link") || "Copy this product link", url);
                }
            }
        });
    }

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
    similarProducts = [];
    renderSimilarProducts();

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
        if (!PriceMatchAPI.hasRecordedPrice(product)) {
            showError(window.pmT?.("This product has no recorded price.") || "This product has no recorded price.");
            return;
        }
        loadedProduct = product;
        renderProduct(product);
        loadSimilarProducts(product);
    } catch (error) {
        showError(window.pmT?.("We couldn't load this product.") || error.message);
    }
}

offerSort?.addEventListener("change", () => {
    if (loadedProduct) displayOffers(loadedProduct);
});
retryButton?.addEventListener("click", loadProduct);
connectSimilarCarousel();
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
    renderSimilarProducts();
    updateReviewGate();
});
document.addEventListener("pm:auth-change", updateReviewGate);
connectReviewGate();