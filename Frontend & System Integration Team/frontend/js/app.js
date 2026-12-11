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
const loadMoreArea = document.getElementById("loadMoreArea");
const loadMoreButton = document.getElementById("loadMoreButton");
const loadMoreStatus = document.getElementById("loadMoreStatus");
const loadMoreSentinel = document.getElementById("loadMoreSentinel");

const PAGE_SIZE = 100;
let currentProducts = [];
let currentTotal = null;
let currentPage = 0;
let currentPageSize = PAGE_SIZE;
let hasNextPage = false;
let isLoadingMore = false;
let loadMoreError = false;
let activeSearch = null;
let searchGeneration = 0;
let loadMoreObserver = null;

window.pmFavoriteIds = new Set();

function selectedSort() {
    if (sortSelect?.value === "low") return "price_asc";
    if (sortSelect?.value === "high") return "price_desc";
    return "relevance";
}

function updateResultsCount() {
    if (!resultsCount) return;
    resultsCount.textContent = currentTotal !== null
        ? currentTotal + (window.pmT?.(" products") || " products") +
            (window.pmT?.(" found · showing ") || " found · showing ") + currentProducts.length
        : currentProducts.length + (window.pmT?.(" products shown") || " products shown");
}

function displayProducts() {
    productGrid.replaceChildren();
    currentProducts.forEach(product => productGrid.appendChild(createProductCard(product)));
    emptyState.hidden = currentProducts.length > 0;
    updateResultsCount();
}

function appendProducts(products) {
    products.forEach(product => productGrid.appendChild(createProductCard(product)));
    updateResultsCount();
}

function updateLoadMoreControls() {
    const shouldShowArea = hasNextPage || isLoadingMore || loadMoreError;
    if (loadMoreArea) loadMoreArea.hidden = !shouldShowArea;

    if (loadMoreButton) {
        loadMoreButton.hidden = !hasNextPage && !loadMoreError;
        loadMoreButton.disabled = isLoadingMore;
        loadMoreButton.textContent = loadMoreError
            ? (window.pmT?.("Retry loading") || "Retry loading")
            : isLoadingMore
                ? (window.pmT?.("Loading more products…") || "Loading more products…")
                : (window.pmT?.("Load more") || "Load more");
    }

    if (loadMoreStatus) {
        loadMoreStatus.hidden = !isLoadingMore && !loadMoreError;
        loadMoreStatus.textContent = loadMoreError
            ? (window.pmT?.("Could not load more products. Try again.") || "Could not load more products. Try again.")
            : (window.pmT?.("Loading more products…") || "Loading more products…");
    }

    if (loadMoreSentinel) {
        loadMoreSentinel.hidden = !hasNextPage || isLoadingMore || loadMoreError;
        updateLoadMoreObserver();
    }
}

function updateLoadMoreObserver() {
    if (!loadMoreSentinel || !("IntersectionObserver" in window)) return;
    if (!loadMoreObserver) {
        loadMoreObserver = new IntersectionObserver(entries => {
            if (entries.some(entry => entry.isIntersecting)) loadMoreProducts();
        }, {
            root: null,
            rootMargin: "600px 0px",
            threshold: 0
        });
    }

    if (hasNextPage && !isLoadingMore && !loadMoreError) {
        loadMoreObserver.observe(loadMoreSentinel);
    } else {
        loadMoreObserver.unobserve(loadMoreSentinel);
    }
}

function hasMoreFromResult(result, loadedCount) {
    if (typeof result.hasNext === "boolean") return result.hasNext;
    if (result.total !== null && result.total !== undefined) return loadedCount < Number(result.total);
    return result.products.length >= currentPageSize;
}

async function loadMoreProducts() {
    if (!activeSearch || !hasNextPage || isLoadingMore || loadMoreError) return;

    const generation = searchGeneration;
    const nextPage = currentPage + 1;
    isLoadingMore = true;
    loadMoreError = false;
    updateLoadMoreControls();

    try {
        const result = await PriceMatchAPI.search({
            query: activeSearch.query,
            categoryId: activeSearch.categoryId,
            limit: currentPageSize,
            offset: currentPage * currentPageSize,
            sort: activeSearch.sort
        });

        if (generation !== searchGeneration) return;

        const knownIds = new Set(currentProducts.map(product => String(product.product_id)));
        const newProducts = result.products.filter(product => {
            const id = product.product_id;
            if (id === null || id === undefined) return true;
            const key = String(id);
            if (knownIds.has(key)) return false;
            knownIds.add(key);
            return true;
        });

        currentProducts.push(...newProducts);
        currentPage = result.page || nextPage;
        currentPageSize = result.pageSize || currentPageSize;
        if (result.total !== null && result.total !== undefined) currentTotal = result.total;
        hasNextPage = result.products.length > 0 && hasMoreFromResult(result, currentProducts.length);

        appendProducts(newProducts);
    } catch (error) {
        if (generation !== searchGeneration) return;
        loadMoreError = true;
    } finally {
        if (generation === searchGeneration) {
            isLoadingMore = false;
            updateLoadMoreControls();
        }
    }
}

async function loadProducts() {
    const generation = ++searchGeneration;
    const params = new URLSearchParams(window.location.search);
    const query = (params.get("q") || "").trim();
    const categoryId = (params.get("category_id") || "").trim();
    const categoryName = (params.get("category_name") || "").trim();
    const sort = selectedSort();

    activeSearch = { query, categoryId, sort };
    currentProducts = [];
    currentTotal = null;
    currentPage = 0;
    currentPageSize = PAGE_SIZE;
    hasNextPage = false;
    isLoadingMore = false;
    loadMoreError = false;

    if (searchInput) searchInput.value = query;
    if (resultsTitle) resultsTitle.textContent = query
        ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
        : categoryName || (window.pmT?.("Products") || "Products");

    loadingState.hidden = false;
    errorState.hidden = true;
    emptyState.hidden = true;
    productGrid.replaceChildren();
    if (loadMoreArea) loadMoreArea.hidden = true;
    if (resultsCount) resultsCount.textContent = window.pmT?.("Loading products…") || "Loading products…";

    try {
        const [result, favoriteProducts] = await Promise.all([
            PriceMatchAPI.search({ query, categoryId, limit: PAGE_SIZE, offset: 0, sort }),
            PriceMatchAPI.favorites().catch(() => [])
        ]);

        if (generation !== searchGeneration) return;

        window.pmFavoriteIds = new Set(favoriteProducts.map(product => String(product.product_id)));
        currentProducts = result.products;
        currentTotal = result.total;
        currentPage = result.page || 1;
        currentPageSize = result.pageSize || PAGE_SIZE;
        hasNextPage = result.products.length > 0 && hasMoreFromResult(result, currentProducts.length);

        loadingState.hidden = true;
        displayProducts();
        updateLoadMoreControls();
    } catch (error) {
        if (generation !== searchGeneration) return;
        loadingState.hidden = true;
        errorState.hidden = false;
        errorMessage.textContent = window.pmT?.("The product service could not be reached.") || error.message;
        if (resultsCount) resultsCount.textContent = window.pmT?.("Products are temporarily unavailable") || "Products could not be loaded";
        updateLoadMoreControls();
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
sortSelect?.addEventListener("change", loadProducts);
retryButton?.addEventListener("click", loadProducts);
loadMoreButton?.addEventListener("click", () => {
    if (loadMoreError) loadMoreError = false;
    loadMoreProducts();
});

if (productGrid) loadProducts();
document.addEventListener("pm:language-change", () => {
    if (productGrid && currentProducts.length) {
        const params = new URLSearchParams(window.location.search);
        const query = (params.get("q") || "").trim();
        const categoryName = (params.get("category_name") || "").trim();
        if (resultsTitle) resultsTitle.textContent = query
            ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
            : categoryName || (window.pmT?.("Products") || "Products");
        displayProducts();
    }
    updateLoadMoreControls();
});
