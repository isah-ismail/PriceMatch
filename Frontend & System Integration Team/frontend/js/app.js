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

function priceValue(product) {
    if (product.lowest_price === null || product.lowest_price === undefined || product.lowest_price === "") return null;
    const price = Number(product.lowest_price);
    return Number.isFinite(price) ? price : null;
}

function compareByPrice(a, b, direction) {
    const aPrice = priceValue(a);
    const bPrice = priceValue(b);
    if (aPrice === null && bPrice === null) return 0;
    if (aPrice === null) return 1;
    if (bPrice === null) return -1;
    return direction === "low" ? aPrice - bPrice : bPrice - aPrice;
}

function displayProducts() {
    const items = [...currentProducts];
    if (sortSelect?.value === "low") items.sort((a, b) => compareByPrice(a, b, "low"));
    if (sortSelect?.value === "high") items.sort((a, b) => compareByPrice(a, b, "high"));

    productGrid.replaceChildren();
    items.forEach(product => productGrid.appendChild(createProductCard(product)));
    emptyState.hidden = items.length > 0;
    if (resultsCount) resultsCount.textContent = items.length + " products shown";
}

async function loadProducts() {
    const params = new URLSearchParams(window.location.search);
    const query = (params.get("q") || "").trim();
    const categoryId = (params.get("category_id") || "").trim();
    const categoryName = (params.get("category_name") || "").trim();

    if (searchInput) searchInput.value = query;
    if (resultsTitle) resultsTitle.textContent = query
        ? 'Results for "' + query + '"'
        : categoryName || "Products";

    loadingState.hidden = false;
    errorState.hidden = true;
    emptyState.hidden = true;
    productGrid.replaceChildren();
    if (resultsCount) resultsCount.textContent = "Loading products…";

    try {
        const result = await PriceMatchAPI.search({ query, categoryId, limit: 24, offset: 0 });
        currentProducts = result.products;
        loadingState.hidden = true;
        displayProducts();
        if (result.total !== null && resultsCount) {
            resultsCount.textContent = result.total + " products found · showing " + currentProducts.length;
        }
    } catch (error) {
        loadingState.hidden = true;
        errorState.hidden = false;
        errorMessage.textContent = error.message;
        if (resultsCount) resultsCount.textContent = "Products could not be loaded";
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
