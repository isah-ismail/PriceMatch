const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const productGrid = document.getElementById("productGrid");
const resultsTitle = document.getElementById("resultsTitle");
const resultsCount = document.getElementById("resultsCount");
const emptyState = document.getElementById("emptyState");
const loadingState = document.getElementById("loadingState");
const errorState = document.getElementById("errorState");
const errorMessage = document.getElementById("errorMessage");
const retryButton = document.getElementById("retryButton");
const sortSelect = document.getElementById("sortSelect");

let currentProducts = [];
let currentTotal = null;
window.pmFavoriteIds = new Set();

function displayProducts() {
    productGrid.replaceChildren();
    const sortedProducts = [...currentProducts];
    if (sortSelect?.value === "low" || sortSelect?.value === "high") {
        sortedProducts.sort((a, b) => {
            const aPrice = a.lowest_price === null || a.lowest_price === undefined || a.lowest_price === ""
                ? null : Number(a.lowest_price);
            const bPrice = b.lowest_price === null || b.lowest_price === undefined || b.lowest_price === ""
                ? null : Number(b.lowest_price);
            const aValid = Number.isFinite(aPrice);
            const bValid = Number.isFinite(bPrice);
            if (!aValid && !bValid) return 0;
            if (!aValid) return 1;
            if (!bValid) return -1;
            return sortSelect.value === "low" ? aPrice - bPrice : bPrice - aPrice;
        });
    }
    sortedProducts.forEach(product => productGrid.appendChild(createProductCard(product)));
    emptyState.hidden = currentProducts.length > 0;
    if (resultsCount) resultsCount.textContent = currentTotal !== null
        ? currentTotal + (window.pmT?.(" products") || " products") + (window.pmT?.(" found · showing ") || " found · showing ") + currentProducts.length
        : currentProducts.length + (window.pmT?.(" products shown") || " products shown");
}

async function loadProducts() {
    const params = new URLSearchParams(window.location.search);
    const query = (params.get("q") || "").trim();
    const categoryId = (params.get("category_id") || "").trim();
    const categoryName = (params.get("category_name") || "").trim();

    if (searchInput) searchInput.value = query;
    if (resultsTitle) resultsTitle.textContent = query
        ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
        : categoryName || (window.pmT?.("Products") || "Products");

    loadingState.hidden = false;
    errorState.hidden = true;
    emptyState.hidden = true;
    productGrid.replaceChildren();
    if (resultsCount) resultsCount.textContent = window.pmT?.("Loading products…") || "Loading products…";

    try {
        const sort = sortSelect?.value === "low" ? "price_asc" :
            sortSelect?.value === "high" ? "price_desc" : "relevance";
        const [result, favoriteProducts] = await Promise.all([
            PriceMatchAPI.search({ query, categoryId, limit: 24, offset: 0, sort }),
            PriceMatchAPI.favorites().catch(() => [])
        ]);
        window.pmFavoriteIds = new Set(favoriteProducts.map(product => String(product.product_id)));
        currentProducts = result.products;
        currentTotal = result.total;
        loadingState.hidden = true;
        displayProducts();
    } catch (error) {
        loadingState.hidden = true;
        errorState.hidden = false;
        errorMessage.textContent = window.pmT?.("The product service could not be reached.") || error.message;
        if (resultsCount) resultsCount.textContent = window.pmT?.("Products are temporarily unavailable") || "Products could not be loaded";
    }
}

if (searchForm) {
    searchForm.addEventListener("submit", event => {
        event.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;
        const destination = new URL(searchForm.action, window.location.href);
        destination.searchParams.set("q", query);
        window.location.href = destination.toString();
    });
}
sortSelect?.addEventListener("change", displayProducts);
retryButton?.addEventListener("click", loadProducts);

if (productGrid) loadProducts();
document.addEventListener("pm:language-change", () => {
    if (productGrid && currentProducts.length) {
        const params = new URLSearchParams(window.location.search), query = (params.get("q") || "").trim(), categoryName = (params.get("category_name") || "").trim();
        if (resultsTitle) resultsTitle.textContent = query ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"' : categoryName || (window.pmT?.("Products") || "Products");
        displayProducts();
    }
});
