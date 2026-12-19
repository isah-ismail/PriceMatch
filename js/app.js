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


const FINANCIAL_CATEGORIES = new Map([
    [90, { rawCategory: 12, banking: true }],
    [104, { rawCategory: 12, banking: false }],
    [103, { rawCategory: 12, banking: true }],
    [146, { rawCategory: 12, banking: true }],
    [147, { rawCategory: 12, banking: true }],
    [148, { rawCategory: 12, banking: true }]
]);
const BANKING_FINANCIAL_CATEGORY_IDS = new Set([103, 146, 147, 148]);
let currentFinancialRecords = null;

function extractFinancialRecords(payload, depth = 0) {
    if (Array.isArray(payload)) return payload;
    if (!payload || typeof payload !== "object" || depth > 4) return [];

    const keys = ["records", "services", "items", "results", "entries", "catalog", "catalog_items", "financial_records", "financial_services", "data"];
    for (const key of keys) {
        const value = payload[key];
        if (Array.isArray(value) && value.length) return value;
        if (value && typeof value === "object" && !Array.isArray(value)) {
            const nested = extractFinancialRecords(value, depth + 1);
            if (nested.length) return nested;
        }
    }

    const recordFields = [
        "provider", "provider_name", "institution", "institution_name", "bank_name",
        "service_name", "fee_name", "recorded_price", "recorded_fee", "price", "fee"
    ];
    return recordFields.some(key => payload[key] !== undefined) ? [payload] : [];
}

function normalizeFinanceSearchText(value) {
    return String(value || "").toLocaleLowerCase("tr-TR").replace(/ı/g, "i");
}

function financialServiceMatchesCategory(record, categoryId) {
    const recordCategoryId = record.categoryId === null || record.categoryId === undefined || record.categoryId === ""
        ? NaN
        : Number(record.categoryId);
    const hasCategoryId = Number.isInteger(recordCategoryId) && recordCategoryId > 0;
    const bankIds = BANKING_FINANCIAL_CATEGORY_IDS;

    if (categoryId === 90 || categoryId === 103) {
        if (hasCategoryId && !bankIds.has(recordCategoryId)) return false;
        if (/insurance|sigorta/.test(normalizeFinanceSearchText(record.categoryName))) return false;
        return true;
    }

    if (hasCategoryId && recordCategoryId === categoryId) return true;
    if (hasCategoryId && recordCategoryId !== 103) return false;

    const categoryText = normalizeFinanceSearchText([
        record.categoryName, record.serviceName, record.variant
    ].filter(Boolean).join(" "));
    if (categoryId === 146) {
        return ["money transfer", "transfer fee", "transfer", "eft", "havale", "fast", "para transfer", "wire transfer", "remittance"]
            .some(term => categoryText.includes(term));
    }
    if (categoryId === 148) {
        return ["annual", "yearly", "yillik", "yıllık", "credit card", "kredi kart", "kart aidat", "card annual", "card fee"]
            .some(term => categoryText.includes(term));
    }
    if (categoryId === 147) {
        if (["money transfer", "eft", "havale", "fast", "annual", "yearly", "yillik", "yıllık", "credit card", "kredi kart", "kart aidat", "card annual", "card fee"]
            .some(term => categoryText.includes(term))) return false;
        return ["other banking", "banking fee", "account fee", "account", "atm fee", "swift fee", "maintenance", "service charge", "cash withdrawal", "overdraft", "bill payment", "hesap ücreti", "hesap ucreti", "diğer bankacılık", "diger bankacilik"]
            .some(term => categoryText.includes(term));
    }
    return false;
}

function financialRecordKey(record) {
    const values = [
        record.provider, record.serviceName, record.price, record.currency,
        record.variant, record.observationDate
    ];
    return values.map(value => normalizeFinanceSearchText(value)).join("|");
}

async function fetchFinancialRecords(categoryId, config) {
    const requests = [
        PriceMatchAPI.inflationCatalog({ rawCategory: config.rawCategory, categoryId })
    ];
    if (config.banking) {
        requests.push(PriceMatchAPI.financialServices({ qualityStatus: "clean" }));
    }

    const results = await Promise.allSettled(requests);
    const catalogResult = results[0];
    const servicesResult = config.banking ? results[1] : null;
    if (catalogResult.status === "rejected" && (!servicesResult || servicesResult.status === "rejected")) {
        throw catalogResult.reason;
    }

    const merged = new Map();
    if (catalogResult.status === "fulfilled") {
        extractFinancialRecords(catalogResult.value).forEach(raw => {
            const record = window.pmNormalizeFinancialRecord(raw, "inflation");
            merged.set(financialRecordKey(record), record);
        });
    }
    if (servicesResult?.status === "fulfilled") {
        extractFinancialRecords(servicesResult.value)
            .map(raw => window.pmNormalizeFinancialRecord(raw, "service"))
            .filter(record => financialServiceMatchesCategory(record, categoryId))
            .forEach(record => merged.set(financialRecordKey(record), record));
    }

    return Array.from(merged.values());
}

function filterAndSortFinancialRecords(records, query, sort) {
    const normalizedQuery = normalizeFinanceSearchText(query).trim();
    const queryTerms = normalizedQuery.split(" ").filter(Boolean);
    let filtered = records.filter(record => {
        if (!queryTerms.length) return true;
        const searchable = normalizeFinanceSearchText([
            record.provider, record.serviceName, record.variant, record.categoryName
        ].filter(Boolean).join(" "));
        return queryTerms.every(term => searchable.includes(term));
    });

    if (sort === "price_asc" || sort === "price_desc") {
        filtered = filtered.slice().sort((a, b) => {
            const aPrice = Number(a.price);
            const bPrice = Number(b.price);
            const aValid = Number.isFinite(aPrice);
            const bValid = Number.isFinite(bPrice);
            if (!aValid && !bValid) return 0;
            if (!aValid) return 1;
            if (!bValid) return -1;
            return sort === "price_asc" ? aPrice - bPrice : bPrice - aPrice;
        });
    }
    return filtered;
}

function updateFinanceEmptyState() {
    const heading = emptyState?.querySelector("h3");
    const description = emptyState?.querySelector("p");
    if (currentFinancialRecords !== null) {
        if (heading) heading.textContent = window.pmT?.("No financial records found") || "No financial records found";
        if (description) description.textContent = window.pmT?.("No insurance or banking records were found for this category.") ||
            "No insurance or banking records were found for this category.";
    } else {
        if (heading) heading.textContent = window.pmT?.("No products found") || "No products found";
        if (description) description.textContent = window.pmT?.("Try another search term.") || "Try another search term.";
    }
}

function displayFinancialRecords() {
    document.body.classList.add("financial-catalog");
    updateFinanceEmptyState();
    productGrid.replaceChildren();

    const start = (currentPage - 1) * PAGE_SIZE;
    currentProducts = currentFinancialRecords.slice(start, start + PAGE_SIZE);
    currentProducts.forEach(record => {
        productGrid.appendChild(window.pmCreateFinancialRecordCard(record));
    });

    emptyState.hidden = currentProducts.length > 0;
    updateResultsCount();
}

function updateResultsCount() {
    if (!resultsCount) return;
    const financial = currentFinancialRecords !== null;
    const itemLabel = financial
        ? (window.pmT?.(" financial records") || " financial records")
        : (window.pmT?.(" products") || " products");
    const shownLabel = financial
        ? (window.pmT?.(" financial records shown") || " financial records shown")
        : (window.pmT?.(" products shown") || " products shown");
    resultsCount.textContent = currentTotal !== null
        ? currentTotal + itemLabel +
            (window.pmT?.(" found · showing ") || " found · showing ") + currentProducts.length
        : currentProducts.length + shownLabel;
}

function displayProducts() {
    currentFinancialRecords = null;
    document.body.classList.remove("financial-catalog");
    updateFinanceEmptyState();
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
    const financialCategoryId = Number(categoryId);
    const financialConfig = FINANCIAL_CATEGORIES.get(financialCategoryId) || null;
    currentFinancialRecords = financialConfig ? [] : null;
    document.body.classList.toggle("financial-catalog", Boolean(financialConfig));
    const sort = selectedSort();
    const pageFromUrl = Number.parseInt(params.get("page") || "1", 10);
    const pageToLoad = Math.max(1, requestedPage || (Number.isFinite(pageFromUrl) ? pageFromUrl : 1));

    activeSearch = { query, categoryId, retailerId, sort };
    currentProducts = [];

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
    if (resultsCount) resultsCount.textContent = financialConfig
        ? (window.pmT?.("Loading financial records…") || "Loading financial records…")
        : (window.pmT?.("Loading products…") || "Loading products…");

    try {
        if (financialConfig) {
            const records = await fetchFinancialRecords(financialCategoryId, financialConfig);
            if (generation !== searchGeneration) return;

            const filteredRecords = filterAndSortFinancialRecords(records, query, sort);
            currentFinancialRecords = filteredRecords;
            currentTotal = filteredRecords.length;
            currentPage = pageToLoad;
            currentTotalPages = Math.max(1, Math.ceil(filteredRecords.length / PAGE_SIZE));

            if (currentPage > currentTotalPages) {
                setPageInUrl(currentTotalPages, "replace");
                await loadProducts({ requestedPage: currentTotalPages });
                return;
            }

            loadingState.hidden = true;
            errorState.hidden = true;
            displayFinancialRecords();
            updatePaginationControls();
            return;
        }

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
    if (!productGrid || currentFinancialRecords !== null) return;
    try {
        const favorites = await PriceMatchAPI.favorites();
        window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
    } catch {
        window.pmFavoriteIds = new Set();
    }
    if (currentProducts.length) displayProducts();
});

document.addEventListener("pm:language-change", () => {
    if (productGrid && (currentProducts.length || currentFinancialRecords !== null)) {
        const params = new URLSearchParams(window.location.search);
        const query = (params.get("q") || "").trim();
        const categoryName = (params.get("category_name") || "").trim();
        const retailerName = (params.get("retailer_name") || "").trim();
        if (resultsTitle) resultsTitle.textContent = query
            ? (window.pmT?.("Results for") || "Results for") + ' "' + query + '"'
            : retailerName
                ? (window.pmT?.("Products from") || "Products from") + " " + retailerName
                : categoryName || (window.pmT?.("Products") || "Products");
        if (currentFinancialRecords !== null) displayFinancialRecords();
        else displayProducts();
    }
    updatePaginationControls();
});
