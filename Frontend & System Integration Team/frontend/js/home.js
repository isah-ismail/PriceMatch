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
    const HOME_CACHE_KEY = "pricematch-home-cache-v4";
    const HOME_CACHE_MAX_AGE = 30 * 60 * 1000;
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
        if (window.innerWidth < 480) return 1;
        if (window.innerWidth < 768) return 2;
        if (window.innerWidth < 1080) return 3;
        return 4;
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

    function retailerSearchUrl(retailer) {
        const id = retailer.retailer_id ?? retailer.id ?? retailer.key;
        if (id === null || id === undefined || String(id).trim() === "") return "pages/search.html";
        const url = new URL("pages/search.html", window.location.href);
        url.searchParams.set("retailer_id", String(id));
        url.searchParams.set("retailer_name", String(retailer.name || retailer.retailer_name || "Retailer"));
        return url.href;
    }

    const compact = matchMedia("(max-width: 640px)");
    compact.addEventListener("change", renderPopularProductLists);
    function renderPopularProductLists() {
        const section = document.getElementById("homePopularSection");
        if (!section || !popularProductGrid) return;
        const title = document.getElementById("homePopularTitle");
        if (title) title.textContent = window.pmT?.("Popular products by category") || "Popular products by category";

        popularProductGrid.replaceChildren();
        popularProductGroups.forEach(group => {

            const article = document.createElement("details");
            article.open = !compact.matches;
            article.className = "home-popular-category";
            const heading = document.createElement("summary");
            heading.textContent = window.pmCategoryName?.(group.category) || group.category.name || "";
            heading.insertAdjacentHTML("afterbegin", pmIcon(group.category.category_id));
            const list = document.createElement("ul");
            group.products.slice(0,3).forEach(product => {
                const item = document.createElement("li");
                const link = document.createElement("a");
                const url = new URL("pages/product.html", window.location.href);
                url.searchParams.set("id", String(product.product_id));
                link.href = url.href;
                link.textContent = product.name || product.title || "Product";
                item.appendChild(link);
                list.appendChild(item);
            });
            const all = document.createElement("a");
            all.href = categoryUrl(group.category);
            all.textContent = pmT("View all products");
            article.append(heading, list, all);
            popularProductGrid.appendChild(article);
        });
        section.hidden = popularProductGrid.children.length === 0;
    }

    function renderCategories() {
        categoryGrid.replaceChildren();
        const roots = new Map(categories
            .filter(item => item && item.parent_category_id == null)
            .map(item => [String(item.slug || ""), item]));


        categoryDefinitions.forEach(definition => {
            const category = roots.get(definition.slug);
            if (!category) return;
            const link = document.createElement("a");
            link.className = "home-category-tile";
            link.href = categoryUrl(category);

            const symbol = document.createElement("span");
            symbol.className = "category-option-icon home-category-symbol";
            symbol.setAttribute("aria-hidden", "true");
            symbol.innerHTML = pmIcon(category.category_id);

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

    function renderProductCards(grid, products, extraClass = "") {
        grid.replaceChildren();
        products.forEach(product => {
            const card = createProductCard(product, "pages/product.html");
            card.classList.add("home-browse-card");
            if (extraClass) card.classList.add(extraClass);
            grid.appendChild(card);
            pmAttachSavingsBadge(card.querySelector(".shop-photo"), product);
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

        cards.forEach((card,i) => {
            card.dir = document.documentElement.dir || "ltr";
            card.inert = i < winterCarouselIndex || i >= winterCarouselIndex + visible;
        });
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
            if (winterViewport.matches(":focus-within,:hover")) return;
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
        const logoRetailers = items.filter(item => item?.name || item?.retailer_name);
        logoRetailers.forEach(retailer => {
            const name = String(retailer.name || retailer.retailer_name || "Retailer");
            const item = document.createElement("a");
            item.className = "home-retailer-item";
            item.title = (window.pmT?.("Browse products from") || "Browse products from") + " " + name;
            item.setAttribute("aria-label", item.title);
            item.href = retailerSearchUrl(retailer);

            const url = retailer.logo_url || retailer.logo;
            try {
                if (!url) throw new Error();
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


        retailerStatus.hidden = logoRetailers.length > 0;
        retailerStatus.textContent = logoRetailers.length
            ? ""
            : (window.pmT?.("Retailer logos are not available right now.") || "Retailer logos are not available right now.");
        document.getElementById("railToggle").hidden = !logoRetailers.length;
    }

    function connectRetailerRail() {
        const toggle = document.getElementById("railToggle");
        const reduced = matchMedia("(prefers-reduced-motion: reduce)");
        let paused = reduced.matches, interacting = false, last = 0, fraction = 0;
        function refresh() {
            toggle.innerHTML = pmIcon(paused ? "play" : "pause");
            toggle.setAttribute("aria-label", pmT(paused ? "Play" : "Pause"));
        }
        toggle.onclick = () => { paused = !paused; refresh(); };
        reduced.onchange = () => { paused = reduced.matches; refresh(); };
        document.addEventListener("pm:language-change", refresh);
        retailerViewport.onpointerdown = () => { interacting = true; };
        retailerViewport.onpointercancel = retailerViewport.onpointerup = retailerViewport.onwheel = () => {
            interacting = false;
            paused = true;
            refresh();
        };
        function tick(now) {
            const elapsed = Math.min(50, now - last);
            last = now;
            if (!paused && !interacting && !retailerViewport.matches(":hover,:focus-within") &&
                retailerViewport.scrollWidth > retailerViewport.clientWidth) {
                fraction += elapsed * 0.03;
                const step = Math.floor(fraction);
                fraction -= step;
                const first = retailerRail.firstElementChild;
                if (!first) return requestAnimationFrame(tick);
                const width = first.offsetWidth + 16;
                if (retailerViewport.scrollLeft + step >= width) {
                    retailerRail.append(first);
                    retailerViewport.scrollLeft -= width - step;
                } else retailerViewport.scrollLeft += step;
            }
            requestAnimationFrame(tick);
        }
        refresh();
        requestAnimationFrame(tick);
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
        const categoriesPromise = window.pmCategories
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
                const selected = uniqueProducts(result.products || [])
                    .filter(product => !seenProducts.has(String(product.product_id)))
                    .slice(0,3);
                selected.forEach(product => seenProducts.add(String(product.product_id)));
                return selected;
            }).slice(0,15);

            popularProductGroups = selectedCategories.flatMap(category => {
                const result = categoryResults.get(String(category.category_id));
                const products = (result?.products || [])
                    .filter(product => PriceMatchAPI.hasRecordedPrice(product))
                    .slice(0,3);
                return [{ category, products }];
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
