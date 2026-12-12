const favoriteGrid = document.getElementById("productGrid");
const favoriteLoading = document.getElementById("loadingState");
const favoriteError = document.getElementById("errorState");
const favoriteErrorMessage = document.getElementById("errorMessage");
const favoriteEmpty = document.getElementById("emptyState");

async function loadFavorites() {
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
            const button = card.querySelector(".favorite-toggle");
            button.setAttribute("aria-pressed", "true");
            button.setAttribute("aria-label", window.pmT("Remove favorite"));
            button.textContent = "♥";
            favoriteGrid.appendChild(card);
        });
    } catch (error) {
        favoriteLoading.hidden = true;
        favoriteError.hidden = false;
        favoriteErrorMessage.textContent = window.pmT(error.message) || window.pmT("Favorites could not be loaded.");
    }
}

document.getElementById("retryButton")?.addEventListener("click", loadFavorites);
loadFavorites();
document.addEventListener("pm:language-change", () => { if (favoriteGrid) loadFavorites(); });
