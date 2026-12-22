const favoriteGrid = document.getElementById("productGrid");
const favoriteLoading = document.getElementById("loadingState");
const favoriteError = document.getElementById("errorState");
const favoriteErrorMessage = document.getElementById("errorMessage");
const favoriteEmpty = document.getElementById("emptyState");
const favoriteAuth = document.getElementById("favoritesAuthState");

let favoritesGeneration = 0;
let favoriteProducts = [];

function renderFavorites() {
    const cards = document.createDocumentFragment();
    for (const product of favoriteProducts) {
        if (!favoriteIds.has(String(product.product_id))) continue;
        const card = createProductCard(product);
        cards.appendChild(card);
        pmAttachSavingsBadge(card.querySelector(".shop-photo"), product);
    }
    favoriteEmpty.hidden = cards.childElementCount > 0;
    favoriteGrid.replaceChildren(cards);
}

async function loadFavorites() {
    const generation = ++favoritesGeneration;
    favoriteProducts = [];
    if (!PriceMatchAPI.isAuthenticated()) {
        favoriteLoading.hidden = true;
        favoriteError.hidden = true;
        favoriteEmpty.hidden = true;
        favoriteAuth.hidden = false;
        favoriteGrid.replaceChildren();
        return;
    }

    favoriteAuth.hidden = true;
    favoriteLoading.hidden = false;
    favoriteError.hidden = true;
    favoriteEmpty.hidden = true;
    favoriteGrid.replaceChildren();
    try {
        const products = await PriceMatchAPI.favorites();
        if (generation !== favoritesGeneration) return;
        favoriteProducts = products;
        setFavoriteProducts(products);
        favoriteLoading.hidden = true;
        renderFavorites();
    } catch (error) {
        if (generation !== favoritesGeneration) return;
        favoriteLoading.hidden = true;
        if (error.code === "auth_required" || error.code === "auth_unavailable") {
            favoriteAuth.hidden = false;
            return;
        }
        favoriteError.hidden = false;
        favoriteErrorMessage.textContent = window.pmT(error.message) || window.pmT("Favorites could not be loaded.");
    }
}

document.getElementById("favoritesSignInButton")?.addEventListener("click", () => {
    document.dispatchEvent(new CustomEvent("pm:auth-required"));
});
document.getElementById("retryButton")?.addEventListener("click", loadFavorites);
loadFavorites();
document.addEventListener("pm:language-change", () => {
    if (favoriteLoading.hidden && favoriteError.hidden && favoriteAuth.hidden) renderFavorites();
});
document.addEventListener("pm:auth-change", loadFavorites);
