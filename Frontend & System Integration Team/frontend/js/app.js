const searchForm = document.getElementById("searchForm");
const searchInput = document.getElementById("searchInput");
const productGrid = document.getElementById("productGrid");
const resultsTitle = document.getElementById("resultsTitle");
const resultsCount = document.getElementById("resultsCount");
const resultsHeading = document.querySelector(".results-heading");
const emptyState = document.getElementById("emptyState");
const loadingState = document.getElementById("loadingState");
const errorState = document.getElementById("errorState");
const errorMessage = document.getElementById("errorMessage");
const retryButton = document.getElementById("retryButton");
const sortSelect = document.getElementById("sortSelect");
const pagination = document.getElementById("pagination");
const firstPageButton = document.getElementById("firstPageButton");
const previousPageButton = document.getElementById("previousPageButton");
const pageJumpForm = document.getElementById("pageJumpForm");
const pageJumpInput = document.getElementById("pageJumpInput");
const pageTotal = document.getElementById("pageTotal");
const nextPageButton = document.getElementById("nextPageButton");
const lastPageButton = document.getElementById("lastPageButton");

const PAGE_SIZE = 50;
let currentProducts = [];
let currentTotal = null;
let currentPage = 1;
let currentTotalPages = 1;
let activeSearch = null;
let searchGeneration = 0;
window.pmFavoriteIds = new Set();

function selectedSort() {
    if (sortSelect?.value === "low") return "price_asc";
    if (sortSelect?.value === "high") return "price_desc";
    const requestedSort = new URLSearchParams(window.location.search).get("sort");
    return ["price_asc", "price_desc"].includes(requestedSort) ? requestedSort : "relevance";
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
    currentProducts.forEach(product => {
        const card = createProductCard(product);
        productGrid.appendChild(card);
        window.pmAttachSavingsBadge?.(card.querySelector(".product-card-media"), product);
    });
    emptyState.hidden = currentProducts.length > 0;
    updateResultsCount();
}

function updatePaginationControls() {
    const visible = currentTotalPages > 1;
    if (pagination) pagination.hidden = !visible;

    if (pageJumpInput) {
        pageJumpInput.min = "1";
        pageJumpInput.max = String(Math.max(1, currentTotalPages));
        pageJumpInput.value = String(currentPage);
        pageJumpInput.disabled = currentTotalPages <= 1;
    }
    if (pageTotal) {
        const locale = document.documentElement.lang === "ar" ? "ar" : document.documentElement.lang === "en" ? "en-GB" : "tr-TR";
        pageTotal.textContent = currentTotalPages.toLocaleString(locale);
    }

    if (firstPageButton) firstPageButton.disabled = currentPage <= 1;
    if (previousPageButton) previousPageButton.disabled = currentPage <= 1;
    if (nextPageButton) nextPageButton.disabled = currentPage >= currentTotalPages;
    if (lastPageButton) lastPageButton.disabled = currentPage >= currentTotalPages;
}

function setPageInUrl(page, mode = "push") {
    const url = new URL(window.location.href);
    if (page <= 1) url.searchParams.delete("page");
    else url.searchParams.set("page", String(page));

    if (mode === "replace") window.history.replaceState({}, "", url);
    else window.history.pushState({}, "", url);
}

async function goToPage(page, { updateHistory = true, scrollToResults = true } = {}) {
    const target = Math.max(1, Math.min(currentTotalPages, Number(page) || 1));
    if (target === currentPage || !activeSearch) return;

    if (updateHistory) setPageInUrl(target);
    await loadProducts({ requestedPage: target });

    if (scrollToResults && resultsHeading) {
        resultsHeading.scrollIntoView({ behavior: "smooth", block: "start" });
    }
}

async function loadProducts({ requestedPage = null } = {}) {
    const generation = ++searchGeneration;
    const params = new URLSearchParams(window.location.search);
    const query = (params.get("q") || "").trim();
    const categoryId = (params.get("category_id") || "").trim();
    const categoryName = (params.get("category_name") || "").trim();
    const retailerId = (params.get("retailer_id") || "").trim();
    const retailerName = (params.get("retailer_name") || "").trim();
    const sort = selectedSort();
    const pageFromUrl = Number.parseInt(params.get("page") || "1", 10);
    const pageToLoad = Math.max(1, requestedPage || (Number.isFinite(pageFromUrl) ? pageFromUrl : 1));

    activeSearch = { query, categoryId, retailerId, sort };

    if (searchInput) searchInput.value = query;
    if (resultsTitle) resultsTitle.textContent = query
        ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
        : retailerName
            ? (window.pmT?.("Products from") || "Products from") + " " + retailerName
            : categoryName || (window.pmT?.("Products") || "Products");

    loadingState.hidden = false;
    errorState.hidden = true;
    emptyState.hidden = true;
    productGrid.replaceChildren();
    if (pagination) pagination.hidden = true;
    if (resultsCount) resultsCount.textContent = window.pmT?.("Loading products…") || "Loading products…";

    try {
        const [result, favoriteProducts] = await Promise.all([
            PriceMatchAPI.search({
                query,
                categoryId,
                retailerId,
                limit: PAGE_SIZE,
                offset: (pageToLoad - 1) * PAGE_SIZE,
                sort
            }),
            PriceMatchAPI.favorites().catch(() => [])
        ]);

        if (generation !== searchGeneration) return;

        currentProducts = result.products;
        currentTotal = result.total;
        currentPage = result.page || pageToLoad;
        currentTotalPages = result.totalPages ??
            (currentTotal !== null ? Math.ceil(currentTotal / PAGE_SIZE) : (result.products.length < PAGE_SIZE ? currentPage : currentPage + 1));

        // If a stale URL points beyond the final page, return to the last valid page.
        if (currentTotalPages > 0 && currentPage > currentTotalPages) {
            setPageInUrl(currentTotalPages, "replace");
            await loadProducts({ requestedPage: currentTotalPages });
            return;
        }

        window.pmFavoriteIds = new Set(favoriteProducts.map(product => String(product.product_id)));
        loadingState.hidden = true;
        displayProducts();
        updatePaginationControls();
    } catch (error) {
        if (generation !== searchGeneration) return;
        loadingState.hidden = true;
        errorState.hidden = false;
        errorMessage.textContent = window.pmT?.("The product service could not be reached.") || error.message;
        if (resultsCount) resultsCount.textContent = window.pmT?.("Products are temporarily unavailable") || "Products could not be loaded";
        updatePaginationControls();
    }
}

if (searchForm) {
    searchForm.addEventListener("submit", event => {
        event.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;
        const destination = new URL(searchForm.action, window.location.href);
        destination.searchParams.set("q", query);
        destination.searchParams.delete("page");
        window.location.href = destination.toString();
    });
}

sortSelect?.addEventListener("change", () => {
    setPageInUrl(1);
    loadProducts({ requestedPage: 1 });
});
retryButton?.addEventListener("click", () => loadProducts());
firstPageButton?.addEventListener("click", () => goToPage(1));
previousPageButton?.addEventListener("click", () => goToPage(currentPage - 1));
nextPageButton?.addEventListener("click", () => goToPage(currentPage + 1));
lastPageButton?.addEventListener("click", () => goToPage(currentTotalPages));
pageJumpInput?.addEventListener("input", () => pageJumpInput.setCustomValidity(""));
pageJumpForm?.addEventListener("submit", async event => {
    event.preventDefault();
    if (!pageJumpInput) return;

    const rawPage = pageJumpInput.value.trim();
    const targetPage = Number(rawPage);
    const digitsOnly = rawPage.length > 0 && Array.from(rawPage).every(char => char >= "0" && char <= "9");
    if (!digitsOnly || !Number.isSafeInteger(targetPage) || targetPage < 1 || targetPage > currentTotalPages) {
        pageJumpInput.setCustomValidity(window.pmT?.("Enter a valid page number within the available range.") ||
            "Enter a valid page number within the available range.");
        pageJumpInput.reportValidity();
        return;
    }

    pageJumpInput.setCustomValidity("");
    await goToPage(targetPage);
});
window.addEventListener("popstate", () => loadProducts());

if (sortSelect) {
    const requestedSort = new URLSearchParams(window.location.search).get("sort");
    if (requestedSort === "price_asc") sortSelect.value = "low";
    else if (requestedSort === "price_desc") sortSelect.value = "high";
}
if (productGrid) loadProducts();

document.addEventListener("pm:auth-change", async () => {
    if (!productGrid) return;
    try {
        const favorites = await PriceMatchAPI.favorites();
        window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
    } catch {
        window.pmFavoriteIds = new Set();
    }
    if (currentProducts.length) displayProducts();
});

document.addEventListener("pm:language-change", () => {
    if (productGrid && currentProducts.length) {
        const params = new URLSearchParams(window.location.search);
        const query = (params.get("q") || "").trim();
        const categoryName = (params.get("category_name") || "").trim();
        const retailerName = (params.get("retailer_name") || "").trim();
        if (resultsTitle) resultsTitle.textContent = query
            ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
            : retailerName
                ? (window.pmT?.("Products from") || "Products from") + " " + retailerName
                : categoryName || (window.pmT?.("Products") || "Products");
        displayProducts();
    }
    updatePaginationControls();
});
