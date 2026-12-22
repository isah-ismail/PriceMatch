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
const sortButton = document.getElementById("sortButton");
const filterButton = document.getElementById("filterButton");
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
let searchController;

function selectedSort() {
    const requestedSort = new URLSearchParams(window.location.search).get("sort");
    return ["price_asc", "price_desc", "savings"].includes(requestedSort) ? requestedSort : "relevance";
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
        if (description) description.textContent = window.pmT?.("Check the spelling or remove a filter.") || "Check the spelling or remove a filter.";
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
    const total = currentProducts.length ? currentTotal ?? currentProducts.length : 0;
    resultsCount.textContent = total.toLocaleString(pmLanguage()) + itemLabel;
    sortButton.disabled = !currentProducts.length;
}

function displayProducts() {
    currentFinancialRecords = null;
    document.body.classList.remove("financial-catalog");
    updateFinanceEmptyState();
    productGrid.replaceChildren();
    currentProducts.forEach(product => {
        const card = createProductCard(product);
        productGrid.appendChild(card);
        window.pmAttachSavingsBadge?.(card.querySelector(".shop-photo"), product);
    });
    emptyState.hidden = currentProducts.length > 0;
    updateResultsCount();
}

function updatePaginationControls() {
    const visible = currentTotalPages > 1 && currentProducts.length && errorState.hidden && loadingState.hidden;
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
        resultsHeading.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start" });
    }
}

async function loadProducts({ requestedPage = null } = {}) {
    const generation = ++searchGeneration;
    searchController?.abort();
    const controller = new AbortController();
    searchController = controller;
    const params = new URLSearchParams(window.location.search);
    const query = (params.get("q") || "").trim();
    const categoryId = (params.get("category_id") || "").trim();
    const retailerId = (params.get("retailer_id") || "").trim();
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
    renderToolbar();
    sortButton.disabled = true;
    loadingState.hidden = false;
    errorState.hidden = true;
    emptyState.hidden = true;
    productGrid.replaceChildren();
    if (pagination) pagination.hidden = true;
    resultsCount.textContent = "";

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

        const result = await PriceMatchAPI.search({
            query,
            categoryId,
            retailerId,
            brandId: params.get("brand_id"),
            minPrice: params.get("min_price"),
            maxPrice: params.get("max_price"),
            limit: PAGE_SIZE,
            offset: (pageToLoad - 1) * PAGE_SIZE,
            sort: sort === "savings" ? "relevance" : sort,
            signal: controller.signal,
            reuseRecent: true
        });

        if (generation !== searchGeneration) return;

        const products = result.products.slice();
        if (sort === "savings") {
            const savings = new Map();
            for (let i = 0; i < products.length; i += 4) {
                if (generation !== searchGeneration) return;
                await Promise.all(products.slice(i, i + 4).map(async item => {
                    const value = await pmGetSavings(item);
                    savings.set(item, value?.currency === "TRY" ? value.amount : 0);
                }));
            }
            if (generation !== searchGeneration) return;
            products.sort((a,b) => savings.get(b) - savings.get(a));
        }
        currentProducts = products;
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

        loadingState.hidden = true;
        displayProducts();
        updatePaginationControls();
    } catch (error) {
        if (generation !== searchGeneration) return;
        loadingState.hidden = true;
        errorState.hidden = false;
        errorMessage.textContent = pmT("Your search is saved. Please try again in a moment.");
        resultsCount.textContent = "";
        updatePaginationControls();
    }
}

const filters = ["category", "brand", "retailer"];
const sheet = document.createElement("dialog");
sheet.className = "sheet search-sheet";
sheet.setAttribute("aria-labelledby", "sheetTitle");
document.body.append(sheet);
errorState.insertAdjacentHTML("afterbegin", pmIcon("info"));
emptyState.insertAdjacentHTML("afterbegin", pmIcon("search"));
let categoryData = [], brandRequest;
pmCategories.then(items => { categoryData = items; renderToolbar(); });

function navigate(params, { keepPage = false } = {}) {
    if (!keepPage) params.delete("page");
    const url = new URL(location.href);
    url.search = params.toString();
    if (url.href !== location.href) history.pushState({}, "", url);
    if (sheet.open) sheet.close();
    window.scrollTo({ top: 0, behavior: "instant" });
    loadProducts();
}

document.getElementById("searchForm").addEventListener("submit", event => {
    event.preventDefault();
    searchInput.disabled = false;
    const params = new URLSearchParams();
    const query = searchInput.value.trim();
    if (query) params.set("q", query);
    navigate(params);
});

function renderToolbar() {
    const params = new URLSearchParams(location.search);
    const query = params.get("q");
    const category = categoryData.find(c => String(c.category_id) === params.get("category_id"));
    const name = pmCategoryName(category) || params.get("category_name");
    resultsTitle.textContent = query ? pmT("Results for") + " “" + query + "”" :
        name || (params.has("retailer_name") ? pmT("Products from") + " " + params.get("retailer_name") : pmT("Products"));
    const chips = document.getElementById("chips");
    chips.replaceChildren();
    function chip(label, keys) {
        const button = document.createElement("button");
        button.textContent = label + " ×";
        button.setAttribute("aria-label", pmT("Remove filter") + " " + label);
        button.onclick = () => {
            keys.forEach(key => params.delete(key));
            navigate(params);
        };
        chips.append(button);
    }
    for (const type of filters) {
        const id = params.get(type + "_id");
        if (id) chip((type === "category" ? name : params.get(type + "_name")) || id, [type + "_id",type + "_name"]);
    }
    if (params.has("min_price") || params.has("max_price")) chip((params.get("min_price") || "0") + " – " + (params.get("max_price") || "∞") + " TRY", ["min_price","max_price"]);
    filterButton.innerHTML = pmIcon("filter") + pmT("Filter") + (chips.childElementCount ? "<b>" + chips.childElementCount + "</b>" : "");
    sortButton.innerHTML = pmIcon("sort") + pmT("Sort");
    sortButton.classList.toggle("active", selectedSort() !== "relevance");
}

function openSheet(title) {
    sheet.innerHTML = '<div class="sheet-head"><h2 id="sheetTitle"></h2><button class="round" data-close></button></div><form></form>';
    sheet.querySelector("h2").textContent = pmT(title);
    const close = sheet.querySelector("button");
    close.innerHTML = pmIcon("close");
    close.setAttribute("aria-label", pmT("Close dialog"));
    sheet.showModal();
    return sheet.querySelector("form");
}

sortButton.onclick = () => {
    const form = openSheet("Sort by");
    const options = [["relevance","Recommended"],["price_asc","Price: Low to High"],["price_desc","Price: High to Low"]];
    if (currentFinancialRecords === null) options.push(["savings","Highest savings (this page)"]);
    options.forEach(([value, label]) => {
        const row = document.createElement("label");
        row.innerHTML = '<input type="radio" name="sort" value="' + value + '">';
        row.firstChild.checked = selectedSort() === value;
        row.append(pmT(label));
        form.append(row);
    });
    form.insertAdjacentHTML("beforeend", '<button class="primary-link">' + pmT("Show products") + '</button>');
    form.onsubmit = event => {
        event.preventDefault();
        const params = new URLSearchParams(location.search);
        params.set("sort", form.elements.sort.value);
        navigate(params, { keepPage: form.elements.sort.value === "savings" });
    };
};

filterButton.onclick = () => {
    const form = openSheet("Filters");
    const params = new URLSearchParams(location.search);
    const controls = {};
    const labels = ["Category","Brand","Retailer"];
    filters.forEach((type,i) => {
        const label = document.createElement("fieldset");
        const legend = document.createElement("legend");
        legend.textContent = pmT(labels[i]);
        const select = document.createElement("select");
        select.hidden = true;
        select.add(new Option(pmT("All"), ""));
        const id = params.get(type + "_id");
        if (id) select.add(new Option(params.get(type + "_name") || id,id,true,true));
        controls[type] = select;
        label.append(legend,select);
        form.append(label);
    });
    form.insertAdjacentHTML("beforeend", '<fieldset><legend>' + pmT("Price range (TRY)") + '</legend><div class="pair"></div></fieldset>' +
        '<div class="pair"><button type="button">' + pmT("Clear all") + '</button><button class="primary-link">' + pmT("Apply filters") + '</button></div>');
    const range = ["min_price","max_price"];
    range.forEach((key,i) => {
        const input = document.createElement("input");
        Object.assign(input, {type:"number", name:key, min:"0", step:"0.01", placeholder:pmT(i ? "Max" : "Min"), value:params.get(key) || ""});
        input.setAttribute("aria-label", input.placeholder);
        form.querySelector(".pair").append(input);
    });
    const min = form.elements.min_price, max = form.elements.max_price;
    form.oninput = () => max.setCustomValidity("");
    function finance() {
        const special = FINANCIAL_CATEGORIES.has(Number(controls.category.value));
        controls.brand.parentElement.hidden = controls.retailer.parentElement.hidden = form.querySelector("fieldset:last-of-type").hidden = special;
        min.disabled = max.disabled = special;
        return special;
    }
    controls.category.onchange = finance;
    finance();
    brandRequest ||= PriceMatchAPI.brands().catch(() => { brandRequest = null; return []; });
    [pmCategories, brandRequest, PriceMatchAPI.retailers().catch(() => [])].forEach((request,i) => {
        request.then(items => {
            const type = filters[i], select = controls[type], selected = select.value;
            const fragment = document.createDocumentFragment();
            for (const item of items) {
                const id = item[type + "_id"] ?? item.id ?? item.key;
                const name = i === 0 ? pmCategoryName(item) : item.name || item[type + "_name"];
                if (name && id != null && String(id) !== params.get(type + "_id")) fragment.append(new Option(name,id));
            }
            select.append(fragment);
            select.value = selected;
            const field = select.parentElement;
            if (select.length === 1) {
                field.append(pmT("Options unavailable"));
                return;
            }
            const list = document.createElement("div");
            list.className = "filter-options";
            // The API accepts one ID per group. Clicking a checked option clears it.
            const options = Array.from(select.options).slice(1);
            function drawOptions(term = "") {
                const matches = options.filter(o => o.text.toLocaleLowerCase(pmLanguage()).includes(term.toLocaleLowerCase(pmLanguage())));
                list.replaceChildren();
                let limit = 0;
                function appendBatch() {
                    const start = limit;
                    limit = Math.min(start + 100, matches.length);
                    matches.slice(start,limit).forEach(appendOption);
                }
                list.onscroll = () => {
                    if (limit < matches.length && list.scrollTop + list.clientHeight >= list.scrollHeight - 48) appendBatch();
                };
                appendBatch();
                function appendOption(option) {
                    const label = document.createElement("label");
                    const check = document.createElement("input");
                    check.type = "checkbox";
                    check.checked = option.selected;
                    check.onchange = () => {
                        list.querySelectorAll("input").forEach(box => { if (box !== check) box.checked = false; });
                        select.value = check.checked ? option.value : "";
                        if (type === "category") finance();
                    };
                    label.append(check,option.text);
                    list.append(label);
                }
            }
            if (options.length > 10) {
                const search = document.createElement("input");
                search.type = "search";
                search.placeholder = pmT("Search options");
                search.setAttribute("aria-label", pmT(labels[i]) + " · " + search.placeholder);
                search.oninput = () => drawOptions(search.value);
                field.append(search);
            }
            field.append(list);
            drawOptions();
        });
    });
    form.querySelector("button").onclick = () => {
        Object.values(controls).forEach(select => select.value = "");
        form.querySelectorAll('input[type="search"]').forEach(input => { input.value = ""; input.oninput(); });
        form.querySelectorAll('input[type="checkbox"]').forEach(box => box.checked = false);
        min.value = max.value = "";
        max.setCustomValidity("");
        finance();
    };
    form.onsubmit = event => {
        event.preventDefault();
        if (!finance() && min.valueAsNumber > max.valueAsNumber) {
            max.setCustomValidity(pmT("Maximum must be at least the minimum."));
            max.reportValidity();
            return;
        }
        for (const [key,select] of Object.entries(controls)) {
            params.delete(key + "_id");
            params.delete(key + "_name");
            if (select.value && !select.parentElement.hidden) {
                params.set(key + "_id",select.value);
                params.set(key + "_name",select.selectedOptions[0].text);
            }
        }
        for (const key of range) {
            const input = form.elements[key];
            params.delete(key);
            if (!input.disabled && input.value) params.set(key,input.value);
        }
        if (finance() && selectedSort() === "savings") params.delete("sort");
        navigate(params);
    };
};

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

if (productGrid) loadProducts();

document.addEventListener("pm:language-change", () => {
    renderToolbar();
    if (!errorState.hidden) errorMessage.textContent = pmT("Your search is saved. Please try again in a moment.");
    else if (loadingState.hidden) {
        if (currentFinancialRecords !== null) displayFinancialRecords();
        else displayProducts();
    }
    updatePaginationControls();
});
