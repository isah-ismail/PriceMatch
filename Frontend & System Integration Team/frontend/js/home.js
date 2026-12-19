(() => {
    const categoryGrid = document.getElementById("homeCategoryTiles");
    const browseGrid = document.getElementById("homeMixedGrid");
    const browseStatus = document.getElementById("homeMixedStatus");
    const winterGrid = document.getElementById("homeWinterGrid");
    const winterStatus = document.getElementById("homeWinterStatus");
    const winterViewport = document.getElementById("homeWinterViewport");
    const winterPrev = document.getElementById("homeWinterPrev");
    const winterNext = document.getElementById("homeWinterNext");
    const retailerViewport = document.getElementById("homeRetailerViewport");
    const retailerRail = document.getElementById("homeRetailerRail");
    const retailerStatus = document.getElementById("homeRetailerStatus");
    const popularProductGrid = document.getElementById("homePopularProductLists");
    let popularProductGroups = [];

    if (!categoryGrid || !browseGrid || !browseStatus || !winterGrid ||
        !winterStatus || !winterViewport || !winterPrev || !winterNext || !retailerViewport || !retailerRail || !retailerStatus || !popularProductGrid) return;

    const categoryDefinitions = [
        { slug:"electronics", hint:"Phones, computers and more" },
        { slug:"home-living", hint:"Appliances and everyday home" },
        { slug:"fashion", hint:"Clothing, shoes and accessories" },
        { slug:"groceries", hint:"Food and daily essentials" },
        { slug:"personal-care", hint:"Personal care and cosmetics" },
        { slug:"recreation", hint:"Books, sport and recreation" }
    ];

    // Keep seasonal work light: one targeted catalogue request per collection.
    const winterSlots = [
        { key:"boots", query:"bot", terms:["bot","çizme","ayakkabı"], limit:2 },
        { key:"jackets", query:"mont", terms:["kaban","mont","ceket","kazak","palto","parka","hırka"], limit:2 },
        { key:"board-games", query:"masa oyunu", terms:["masa oyunu","kutu oyunu","board game","arcade","langırt","langirt","bilardo","monopoly","scrabble","satranç","satranc","dama","puzzle"], limit:2 },
        { key:"festive-lighting", query:"ışık", terms:["yılbaşı ışığı","yılbaşı","noel","ışık zinciri","dekoratif ışık","dekoratif led","led şerit","led ışık"], limit:2 },
        { key:"christmas-new-year", query:"yılbaşı", terms:["yılbaşı","noel","advent","çam ağacı","yeni yıl","hediye sepeti","yılbaşı sepeti"], limit:2 },
        { key:"winter-home", query:"battaniye", terms:["battaniye","ısıtıcı","yorgan","şömine","termofor","soba"], limit:2 }
    ];

    let categories = [];
    let browseProducts = [];
    let winterProducts = [];
    let winterCarouselIndex = 0;
    let winterAutoplayTimer = null;
    let winterSwipeStartX = null;
    let retailers = [];
    const HOME_CACHE_KEY = "pricematch-home-cache-v3";
    const HOME_CACHE_MAX_AGE = 30 * 60 * 1000;
    const savingsTargets = new WeakMap();
    let savingsObserver = null;

    try {
        if ("IntersectionObserver" in window) {
            savingsObserver = new IntersectionObserver(entries => {
                entries.forEach(entry => {
                    if (!entry.isIntersecting) return;
                    savingsObserver.unobserve(entry.target);
                    const product = savingsTargets.get(entry.target);
                    if (product) loadSavingsBadge(entry.target, product);
                });
            }, { rootMargin:"40px 0px" });
        }
    } catch {
        savingsObserver = null;
    }

    function saveHomeCache() {
        if (!categories.length || !browseProducts.length) return;
        try {
            const payload = {
                savedAt:Date.now(),
                categories,
                browseProducts,
                winterProducts,
                retailers
            };
            localStorage.setItem(HOME_CACHE_KEY, JSON.stringify(payload));
        } catch {
            // Storage may be unavailable or full; live API loading still works.
        }
    }

    function restoreHomeCache() {
        try {
            const raw = localStorage.getItem(HOME_CACHE_KEY);
            if (!raw) return false;
            const cached = JSON.parse(raw);
            if (!cached || !Array.isArray(cached.categories) ||
                !cached.categories.length ||
                !Array.isArray(cached.browseProducts) ||
                !cached.browseProducts.length ||
                !Array.isArray(cached.winterProducts) ||
                !Array.isArray(cached.retailers)) return false;
            if (!Number.isFinite(cached.savedAt) ||
                Date.now() - cached.savedAt > HOME_CACHE_MAX_AGE ||
                Date.now() < cached.savedAt) return false;

            categories = cached.categories;
            browseProducts = cached.browseProducts;
            winterProducts = cached.winterProducts;
            retailers = cached.retailers;
            window.pmFavoriteIds = window.pmFavoriteIds || new Set();

            renderCategories();
            renderBrowseProducts();
            browseStatus.hidden = browseProducts.length > 0;
            browseStatus.textContent = browseProducts.length ? "" :
                (window.pmT?.("Finding products…") || "Finding products…");
            renderWinterProducts();
            renderRetailers(retailers);
            return true;
        } catch {
            return false;
        }
    }

    const categoryIconMarkup = {
        101: '<path d="M4 9h16l-1.2 11H5.2L4 9Z"/><path d="M3 9 7 4h10l4 5M9 13v3M15 13v3"/>',
        100: '<path d="M8 3h8l-1 7a3 3 0 0 1-6 0L8 3Z"/><path d="M12 13v7M8 21h8"/>',
        99: '<path d="m8 4 4 2 4-2 5 4-3 4-2-1v10H8V11l-2 1-3-4 5-4Z"/><path d="m8 4 4 4 4-4"/>',
        98: '<path d="m3 11 9-8 9 8"/><path d="M5 10v10h14V10M9 20v-6h6v6"/>',
        97: '<path d="M4 11V8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v8H4v-5Z"/><path d="M4 12H2v5h20v-5h-2M6 17v3M18 17v3"/>',
        96: '<path d="M20.5 8.5c0 5.2-8.5 11-8.5 11s-8.5-5.8-8.5-11A4.5 4.5 0 0 1 12 6.3a4.5 4.5 0 0 1 8.5 2.2Z"/><path d="M3 12h4l2-3 3 6 2-3h7"/>',
        95: '<path d="M5 17h14l1.5-5.5a2 2 0 0 0-1.9-2.5H5.4a2 2 0 0 0-1.9 2.5L5 17Z"/><path d="M6 17v2M18 17v2M4 13h16M7 9l1-3h8l1 3"/><circle cx="7" cy="15" r=".8"/><circle cx="17" cy="15" r=".8"/>',
        94: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M10 5h4M11 18.5h2"/>',
        93: '<path d="M8 4h8l-1 6a3 3 0 0 1-6 0L8 4Z"/><path d="M8 6H5a3 3 0 0 0 3 5M16 6h3a3 3 0 0 1-3 5M12 13v5M8 21h8M9 18h6"/>',
        92: '<path d="M3 5.5A2.5 2.5 0 0 1 5.5 3H11v17H5.5A2.5 2.5 0 0 0 3 22V5.5ZM21 5.5A2.5 2.5 0 0 0 18.5 3H13v17h5.5A2.5 2.5 0 0 1 21 22V5.5Z"/>',
        91: '<path d="M4 3v6a3 3 0 0 0 6 0V3M7 3v18M17 3v18M17 3c-2 2-3 4-3 7h3"/>',
        90: '<path d="M12 2 20 5v6c0 5-3.5 8.5-8 11-4.5-2.5-8-6-8-11V5l8-3Z"/><path d="m8.5 12 2.2 2.2 4.8-5"/>',
        89: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c.6-3.4 2.6-5 6-5 2 0 3.4.5 4.4 1.6M17 3v6M14 6h6M18 13v7M14.5 16.5h7"/>'
    };

    function makeCategoryIcon(categoryId) {
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("width", "22");
        svg.setAttribute("height", "22");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "1.65");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        svg.setAttribute("aria-hidden", "true");
        svg.innerHTML = categoryIconMarkup[Number(categoryId)] || '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M8 12h8"/>';
        return svg;
    }

    function categoryUrl(category) {
        const url = new URL("pages/search.html", window.location.href);
        url.searchParams.set("category_id", String(category.category_id));
        url.searchParams.set("category_name", category.name);
        return url.href;
    }

    function validProduct(product) {
        return product &&
            product.product_id !== null &&
            product.product_id !== undefined &&
            product.image_url &&
            PriceMatchAPI.hasRecordedPrice(product);
    }

    function uniqueProducts(products) {
        const seen = new Set();
        return products.filter(product => {
            const key = String(product.product_id);
            if (seen.has(key) || !validProduct(product)) return false;
            seen.add(key);
            return true;
        });
    }

    function isWorkwearProduct(product) {
        const text = [product.name, product.brand?.name, product.category?.name]
            .filter(Boolean).join(" ").toLocaleLowerCase("tr-TR");
        const excluded = ["iş montu","işçi","iş elbisesi","iş güvenliği","reflektör","bondit","yelek","üniforma","şantiye","güvenlik kıyafeti"];
        return excluded.some(term => text.includes(term));
    }

    function winterProductKey(product) {
        return String(product.name || "")
            .toLocaleLowerCase("tr-TR")
            .replace(/\b(xs|s|m|l|xl|xxl|xxxl|36|38|40|42|44|46|48|50)\b/g, " ")
            .replace(/[ıİ]/g, "i")
            .replace(/[^a-z0-9]+/g, " ")
            .trim()
            .replace(/\s+/g, " ");
    }

    function getBrowseColumnCount() {
        if (window.innerWidth <= 620) return 2;
        if (window.innerWidth <= 900) return 3;
        if (window.innerWidth <= 1160) return 4;
        return 5;
    }

    function getCompleteBrowseSelection() {
        const columns = getBrowseColumnCount();
        const available = Math.min(browseProducts.length, 15);
        const completeRows = Math.floor(available / columns);
        return browseProducts.slice(0, completeRows > 0 ? completeRows * columns : available);
    }

    async function findWinterProducts(slot) {
        try {
            const result = await PriceMatchAPI.search({
                query:slot.query,
                limit:12,
                offset:0,
                sort:"relevance"
            });
            const matches = uniqueProducts(result.products || []).filter(product => {
                if (!validProduct(product) || isWorkwearProduct(product)) return false;
                const name = String(product.name || "").toLocaleLowerCase("tr-TR");
                const category = String(product.category?.name || "").toLocaleLowerCase("tr-TR");
                const searchable = name + " " + category;
                return slot.terms.some(term => searchable.includes(term.toLocaleLowerCase("tr-TR")));
            });

            const found = [];
            const seen = new Set();
            matches.forEach(product => {
                const id = String(product.product_id);
                const key = winterProductKey(product);
                if (seen.has(id) || !key || found.some(item => winterProductKey(item) === key)) return;
                seen.add(id);
                found.push(product);
            });
            return found.slice(0, slot.limit);
        } catch {
            return [];
        }
    }

    function renderFooterCategories(items) {
        const nav = document.getElementById("homeFooterCategories");
        if (!nav) return;
        nav.replaceChildren();
        items.filter(item => item && item.parent_category_id == null).slice(0,8).forEach(category => {
            const link = document.createElement("a");
            link.href = categoryUrl(category);
            link.textContent = window.pmCategoryName?.(category) || category.name;
            nav.appendChild(link);
        });
    }

    function retailerSearchUrl(retailer) {
        const id = retailer.retailer_id ?? retailer.id ?? retailer.key;
        if (id === null || id === undefined || String(id).trim() === "") return "pages/search.html";
        const url = new URL("pages/search.html", window.location.href);
        url.searchParams.set("retailer_id", String(id));
        url.searchParams.set("retailer_name", String(retailer.name || retailer.retailer_name || "Retailer"));
        return url.href;
    }

    function renderFooterRetailers(items) {
        const nav = document.getElementById("homeFooterRetailers");
        if (!nav) return;
        nav.replaceChildren();
        const sorted = Array.from(items || [])
            .filter(item => item && (item.retailer_id !== undefined || item.id !== undefined || item.key !== undefined))
            .sort((a, b) => String(a.name || a.retailer_name || "").localeCompare(
                String(b.name || b.retailer_name || ""),
                document.documentElement.lang || "en",
                { sensitivity:"base" }
            ));
        const seen = new Set();
        sorted.forEach(retailer => {
            const name = String(retailer.name || retailer.retailer_name || "").trim();
            const id = retailer.retailer_id ?? retailer.id ?? retailer.key;
            const identity = id === null || id === undefined || id === ""
                ? "name:" + name.toLocaleLowerCase()
                : "id:" + String(id);
            if (!name || seen.has(identity)) return;
            seen.add(identity);
            const link = document.createElement("a");
            link.href = retailerSearchUrl(retailer);
            link.textContent = name;
            nav.appendChild(link);
        });
    }

    function renderPopularProductLists() {
        const section = document.getElementById("homePopularSection");
        if (!section || !popularProductGrid) return;
        const title = document.getElementById("homePopularTitle");
        const description = document.getElementById("homePopularDescription");
        if (title) title.textContent = window.pmT?.("Popular products by category") || "Popular products by category";
        if (description) description.textContent = window.pmT?.("Explore popular products from each category.") ||
            "Explore popular products from each category.";

        popularProductGrid.replaceChildren();
        popularProductGroups.forEach(group => {
            if (!group.products.length) return;
            const article = document.createElement("article");
            article.className = "home-popular-category";
            const heading = document.createElement("h3");
            heading.textContent = window.pmCategoryName?.(group.category) || group.category.name || "";
            const list = document.createElement("ul");
            group.products.forEach(product => {
                const item = document.createElement("li");
                const link = document.createElement("a");
                const url = new URL("pages/product.html", window.location.href);
                url.searchParams.set("id", String(product.product_id));
                link.href = url.href;
                link.textContent = product.name || product.title || "Product";
                item.appendChild(link);
                list.appendChild(item);
            });
            article.append(heading, list);
            popularProductGrid.appendChild(article);
        });
        section.hidden = popularProductGrid.children.length === 0;
    }

    function renderCategories() {
        categoryGrid.replaceChildren();
        const roots = new Map(categories
            .filter(item => item && item.parent_category_id == null)
            .map(item => [String(item.slug || ""), item]));

        renderFooterCategories(categories);
        categoryDefinitions.forEach(definition => {
            const category = roots.get(definition.slug);
            if (!category) return;
            const link = document.createElement("a");
            link.className = "home-category-tile";
            link.href = categoryUrl(category);

            const symbol = document.createElement("span");
            symbol.className = "category-option-icon home-category-symbol";
            symbol.setAttribute("aria-hidden", "true");
            symbol.appendChild(makeCategoryIcon(category.category_id));

            const copy = document.createElement("span");
            copy.className = "home-category-copy";
            const name = document.createElement("strong");
            name.textContent = window.pmCategoryName?.(category) || category.name;
            const hint = document.createElement("small");
            hint.textContent = window.pmT?.(definition.hint) || definition.hint;
            copy.append(name, hint);

            const arrow = document.createElement("span");
            arrow.className = "home-category-arrow";
            arrow.textContent = "↗";
            arrow.setAttribute("aria-hidden", "true");
            link.append(symbol, copy, arrow);
            categoryGrid.appendChild(link);
        });
    }

    function loadSavingsBadge(media, product) {
        window.pmLoadSavingsBadge?.(media, product);
    }

    function attachSavingsBadge(card, product) {
        const media = card.querySelector(".product-card-media");
        if (!media) return;

        if (savingsObserver) {
            savingsTargets.set(media, product);
            savingsObserver.observe(media);
        } else {
            loadSavingsBadge(media, product);
        }
    }

    function renderProductCards(grid, products, extraClass = "") {
        grid.replaceChildren();
        products.forEach(product => {
            const card = createProductCard(product, "pages/product.html");
            card.classList.add("home-browse-card");
            if (extraClass) card.classList.add(extraClass);
            grid.appendChild(card);
            attachSavingsBadge(card, product);
        });
    }

    function renderBrowseProducts() {
        renderProductCards(browseGrid, getCompleteBrowseSelection());
    }

    function renderWinterProducts() {
        const section = document.getElementById("homeWinterSection");
        const hasProducts = winterProducts.length > 0;
        if (section) section.hidden = !hasProducts;
        winterStatus.hidden = true;
        winterStatus.textContent = "";
        winterGrid.replaceChildren();
        winterCarouselIndex = 0;
        if (!hasProducts) {
            updateWinterCarousel();
            stopWinterAutoplay();
            return;
        }
        renderProductCards(winterGrid, winterProducts, "home-winter-product");
        requestAnimationFrame(() => {
            updateWinterCarousel();
            startWinterAutoplay();
        });
    }

    function winterVisibleCount() {
        if (window.innerWidth <= 480) return 1;
        if (window.innerWidth <= 900) return 2;
        return 3;
    }

    function updateWinterCarousel() {
        const cards = Array.from(winterGrid.children);
        const visible = winterVisibleCount();
        const maxIndex = Math.max(0, cards.length - visible);
        winterCarouselIndex = Math.max(0, Math.min(winterCarouselIndex, maxIndex));

        cards.forEach(card => { card.dir = document.documentElement.dir || "ltr"; });
        const firstCard = cards[0];
        const cardWidth = firstCard ? firstCard.getBoundingClientRect().width : 0;
        const styles = getComputedStyle(winterGrid);
        const gap = parseFloat(styles.columnGap || styles.gap) || 0;
        const offset = winterCarouselIndex * (cardWidth + gap);
        winterGrid.style.transform = "translate3d(" + (document.documentElement.dir === "rtl" ? offset : -offset) + "px,0,0)";

        const hasOverflow = cards.length > visible;
        winterPrev.hidden = !hasOverflow;
        winterNext.hidden = !hasOverflow;
        winterPrev.disabled = !hasOverflow || winterCarouselIndex === 0;
        winterNext.disabled = !hasOverflow || winterCarouselIndex >= maxIndex;
        winterPrev.setAttribute("aria-disabled", String(winterPrev.disabled));
        winterNext.setAttribute("aria-disabled", String(winterNext.disabled));
    }

    function stopWinterAutoplay() {
        if (winterAutoplayTimer) window.clearInterval(winterAutoplayTimer);
        winterAutoplayTimer = null;
    }

    function startWinterAutoplay() {
        stopWinterAutoplay();
        if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
        if (document.hidden || winterProducts.length <= winterVisibleCount()) return;
        winterAutoplayTimer = window.setInterval(() => {
            const maxIndex = Math.max(0, winterGrid.children.length - winterVisibleCount());
            winterCarouselIndex = winterCarouselIndex >= maxIndex ? 0 : winterCarouselIndex + 1;
            updateWinterCarousel();
        }, 5600);
    }

    function moveWinterCarousel(direction) {
        const maxIndex = Math.max(0, winterGrid.children.length - winterVisibleCount());
        winterCarouselIndex = Math.max(0, Math.min(maxIndex, winterCarouselIndex + direction));
        updateWinterCarousel();
        startWinterAutoplay();
    }

    function connectWinterCarousel() {
        winterPrev.addEventListener("click", () => moveWinterCarousel(-1));
        winterNext.addEventListener("click", () => moveWinterCarousel(1));

        winterViewport.addEventListener("mouseenter", stopWinterAutoplay);
        winterViewport.addEventListener("mouseleave", startWinterAutoplay);
        winterViewport.addEventListener("focusin", stopWinterAutoplay);
        winterViewport.addEventListener("focusout", startWinterAutoplay);
        winterViewport.addEventListener("touchstart", event => {
            winterSwipeStartX = event.changedTouches?.[0]?.clientX ?? null;
            stopWinterAutoplay();
        }, { passive:true });
        winterViewport.addEventListener("touchend", event => {
            const endX = event.changedTouches?.[0]?.clientX;
            if (winterSwipeStartX !== null && Number.isFinite(endX)) {
                const distance = endX - winterSwipeStartX;
                if (Math.abs(distance) > 42) moveWinterCarousel(distance > 0 ? -1 : 1);
            }
            winterSwipeStartX = null;
            startWinterAutoplay();
        }, { passive:true });
        document.addEventListener("visibilitychange", () => {
            if (document.hidden) stopWinterAutoplay();
            else startWinterAutoplay();
        });
        window.addEventListener("resize", updateWinterCarousel);
    }

    function renderRetailers(items) {
        retailerRail.replaceChildren();
        const logoRetailers = items.filter(item => item && (item.logo_url || item.logo));
        logoRetailers.forEach(retailer => {
            const name = String(retailer.name || retailer.retailer_name || "Retailer");
            const item = document.createElement("a");
            item.className = "home-retailer-item";
            item.title = (window.pmT?.("Browse products from") || "Browse products from") + " " + name;
            item.setAttribute("aria-label", item.title);
            item.href = retailerSearchUrl(retailer);

            const url = retailer.logo_url || retailer.logo;
            try {
                const imageUrl = new URL(url, window.location.href);
                if (!["http:", "https:"].includes(imageUrl.protocol)) throw new Error("Invalid logo URL");
                const image = document.createElement("img");
                image.className = "home-retailer-logo";
                image.src = imageUrl.href;
                image.alt = name + " logo";
                image.loading = "lazy";
                image.decoding = "async";
                image.addEventListener("error", () => {
                    image.remove();
                    item.textContent = name;
                }, { once:true });
                item.appendChild(image);
            } catch {
                item.textContent = name;
            }
            retailerRail.appendChild(item);
        });

        renderFooterRetailers(items);
        retailerStatus.hidden = logoRetailers.length > 0;
        retailerStatus.textContent = logoRetailers.length
            ? ""
            : (window.pmT?.("Retailer logos are not available right now.") || "Retailer logos are not available right now.");
        requestAnimationFrame(updateRetailerButtons);
    }


    function updateRetailerButtons() {
        const previous = document.getElementById("homeRetailerPrev");
        const next = document.getElementById("homeRetailerNext");
        previous.disabled = retailerViewport.scrollLeft <= 2;
        next.disabled = retailerViewport.scrollLeft + retailerViewport.clientWidth >= retailerViewport.scrollWidth - 2;
    }

    function connectRetailerRail() {
        const previous = document.getElementById("homeRetailerPrev");
        const next = document.getElementById("homeRetailerNext");
        const amount = () => Math.max(240, Math.round(retailerViewport.clientWidth * 0.72));
        previous.addEventListener("click", () => retailerViewport.scrollBy({ left:-amount(), behavior:"smooth" }));
        next.addEventListener("click", () => retailerViewport.scrollBy({ left:amount(), behavior:"smooth" }));
        retailerViewport.addEventListener("scroll", updateRetailerButtons, { passive:true });
        retailerViewport.addEventListener("keydown", event => {
            if (event.key === "ArrowRight") retailerViewport.scrollBy({ left:amount(), behavior:"smooth" });
            if (event.key === "ArrowLeft") retailerViewport.scrollBy({ left:-amount(), behavior:"smooth" });
        });
        window.addEventListener("resize", updateRetailerButtons);
    }

    async function loadHome() {
        const homeLoadStartedAt = performance.now();
        const hadFreshCache = restoreHomeCache();
        const cachedCategories = hadFreshCache && categories.length ? categories.slice() : null;

        if (!hadFreshCache) {
            browseStatus.hidden = false;
            browseStatus.textContent = window.pmT?.("Finding products…") || "Finding products…";
            winterStatus.hidden = true;
            retailerStatus.hidden = false;
            retailerStatus.textContent = window.pmT?.("Loading retailer logos…") || "Loading retailer logos…";
        }

        window.pmFavoriteIds = window.pmFavoriteIds || new Set();

        // Revalidate categories in the background when a recent homepage snapshot exists.
        const categoriesPromise = PriceMatchAPI.categories()
            .then(value => {
                categories = value;
                renderCategories();
                return value;
            })
            .catch(() => {
                if (!hadFreshCache) categoryGrid.replaceChildren();
                return categories;
            });

        // These sections do not block the product shelf.
        PriceMatchAPI.retailers().then(items => {
            retailers = items;
            renderRetailers(retailers);
            saveHomeCache();
        }).catch(() => {
            if (!retailers.length) {
                retailerRail.replaceChildren();
                retailerStatus.hidden = false;
                retailerStatus.textContent = window.pmT?.("Retailer logos could not be loaded.") ||
                    "Retailer logos could not be loaded.";
            }
        });

        if (PriceMatchAPI.isAuthenticated?.()) {
            PriceMatchAPI.favorites().then(items => {
                window.pmFavoriteIds = new Set(items.map(product => String(product.product_id)));
                renderBrowseProducts();
                renderWinterProducts();
            }).catch(() => {
                window.pmFavoriteIds = new Set();
            });
        }

        // Use cached category IDs immediately on repeat visits; otherwise wait for categories once.
        const browseCategories = cachedCategories || await categoriesPromise;
        const roots = new Map(browseCategories
            .filter(category => category && category.parent_category_id == null)
            .map(category => [String(category.slug || ""), category]));
        const selectedCategories = categoryDefinitions
            .map(definition => roots.get(definition.slug))
            .filter(Boolean);

        const categoryResults = new Map();
        let completedBrowseRequests = 0;

        let firstBrowsePaintLogged = false;
        function publishBrowseResults(force = false) {
            const seenProducts = new Set();
            browseProducts = selectedCategories.flatMap(category => {
                const result = categoryResults.get(String(category.category_id));
                if (!result) return [];
                return uniqueProducts(result.products || [])
                    .filter(product => {
                        const id = String(product.product_id);
                        if (seenProducts.has(id)) return false;
                        seenProducts.add(id);
                        return true;
                    })
                    .slice(0,3);
            }).slice(0,15);

            popularProductGroups = selectedCategories.flatMap(category => {
                const result = categoryResults.get(String(category.category_id));
                const products = (result?.products || [])
                    .filter(product => PriceMatchAPI.hasRecordedPrice(product))
                    .slice(0,8);
                return products.length ? [{ category, products }] : [];
            });
            renderPopularProductLists();

            // Preserve complete rows, but do not wait for the slowest category request.
            if (force || browseProducts.length >= getBrowseColumnCount()) {
                renderBrowseProducts();
                browseStatus.hidden = browseProducts.length > 0;
                browseStatus.textContent = browseProducts.length
                    ? ""
                    : (window.pmT?.("No products are currently listed.") || "No products are currently listed.");
                if (!firstBrowsePaintLogged && browseProducts.length) {
                    firstBrowsePaintLogged = true;
                    console.info("[Fiyatto] First browse row rendered in " +
                        Math.round(performance.now() - homeLoadStartedAt) + "ms" +
                        (hadFreshCache ? " after cached first paint" : ""));
                }
            }
        }

        const browseRequests = selectedCategories.map(category =>
            PriceMatchAPI.search({
                categoryId:category.category_id,
                limit:10,
                offset:0,
                sort:"relevance"
            }).then(result => {
                categoryResults.set(String(category.category_id), result);
                completedBrowseRequests += 1;
                publishBrowseResults(completedBrowseRequests === selectedCategories.length);
                return result;
            }).catch(error => {
                completedBrowseRequests += 1;
                publishBrowseResults(completedBrowseRequests === selectedCategories.length);
                throw error;
            })
        );

        await Promise.allSettled(browseRequests);
        publishBrowseResults(true);
        saveHomeCache();
        console.info("[Fiyatto] Browse products ready in " + Math.round(performance.now() - homeLoadStartedAt) + "ms" + (hadFreshCache ? " (cached first paint)" : ""));

        // Seasonal searches start only after the browse shelf appears, then publish as each returns.
        const winterResultsByKey = new Map();
        let completedWinterRequests = 0;

        function publishWinterResults() {
            const seenWinterIds = new Set(browseProducts.map(product => String(product.product_id)));
            const seenWinterNames = new Set();
            winterProducts = [];
            winterSlots.forEach(slot => {
                (winterResultsByKey.get(slot.key) || []).forEach(product => {
                    if (!product) return;
                    const id = String(product.product_id);
                    const nameKey = winterProductKey(product);
                    if (seenWinterIds.has(id) || !nameKey || seenWinterNames.has(nameKey) ||
                        isWorkwearProduct(product)) return;
                    seenWinterIds.add(id);
                    seenWinterNames.add(nameKey);
                    winterProducts.push(product);
                });
            });
            winterProducts = winterProducts.slice(0,10);
            renderWinterProducts();
            if (winterProducts.length) saveHomeCache();
        }

        const winterRequests = winterSlots.map(slot =>
            findWinterProducts(slot).then(products => {
                winterResultsByKey.set(slot.key, products);
                completedWinterRequests += 1;
                publishWinterResults();
                if (completedWinterRequests === winterSlots.length) {
                    console.info("[Fiyatto] Winter collection ready in " +
                        Math.round(performance.now() - homeLoadStartedAt) + "ms");
                }
                return products;
            }).catch(() => {
                winterResultsByKey.set(slot.key, []);
                completedWinterRequests += 1;
                if (completedWinterRequests === winterSlots.length) publishWinterResults();
                return [];
            })
        );
        Promise.allSettled(winterRequests).then(() => {
            publishWinterResults();
            saveHomeCache();
        });
    }

    document.addEventListener("pm:language-change", () => {
        renderCategories();
        renderBrowseProducts();
        renderPopularProductLists();
        renderWinterProducts();
        updateWinterCarousel();
    });

    document.addEventListener("pm:auth-change", async () => {
        try {
            const favorites = await PriceMatchAPI.favorites();
            window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
        } catch {
            window.pmFavoriteIds = new Set();
        }
        renderBrowseProducts();
        renderWinterProducts();
    });

    let currentBrowseColumns = getBrowseColumnCount();
    window.addEventListener("resize", () => {
        const nextColumns = getBrowseColumnCount();
        if (nextColumns !== currentBrowseColumns) {
            currentBrowseColumns = nextColumns;
            renderBrowseProducts();
        }
    });

    connectRetailerRail();
    connectWinterCarousel();
    loadHome();
})();
