const favoriteGrid = document.getElementById("productGrid");
const favoriteLoading = document.getElementById("loadingState");
const favoriteError = document.getElementById("errorState");
const favoriteErrorMessage = document.getElementById("errorMessage");
const favoriteEmpty = document.getElementById("emptyState");
const favoriteAuth = document.getElementById("favoritesAuthState");

async function loadFavorites() {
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
        window.pmFavoriteIds = new Set(products.map(product => String(product.product_id)));
        favoriteLoading.hidden = true;
        favoriteEmpty.hidden = products.length > 0;
        products.forEach(product => {
            const card = createProductCard(product);
            favoriteGrid.appendChild(card);
            pmAttachSavingsBadge(card.querySelector(".shop-photo"), product);
        });
    } catch (error) {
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
document.addEventListener("pm:language-change", () => { if (favoriteGrid) loadFavorites(); });
document.addEventListener("pm:auth-change", loadFavorites);
