(() => {
    const quickGrid = document.getElementById("homeQuickLinks");
    const categoryGrid = document.getElementById("homeCategoryTiles");
    const lowGrid = document.getElementById("homeLowGrid");
    const lowStatus = document.getElementById("homeLowStatus");
    const multiGrid = document.getElementById("homeMultiGrid");
    const multiStatus = document.getElementById("homeMultiStatus");
    const retailerRail = document.getElementById("homeRetailerRail");

    if (!quickGrid || !categoryGrid || !lowGrid || !lowStatus ||
        !multiGrid || !multiStatus || !retailerRail) return;

    const featured = [
        { slug: "electronics", tone: "violet", icon: "▣", title: "Technology", subtitle: "Phones, computers and more" },
        { slug: "home-living", tone: "mint", icon: "⌂", title: "Home & living", subtitle: "Appliances and everyday home" },
        { slug: "fashion", tone: "coral", icon: "◇", title: "Fashion", subtitle: "Clothing, shoes and accessories" },
        { slug: "groceries", tone: "amber", icon: "▤", title: "Groceries", subtitle: "Food and daily essentials" },
        { slug: "personal-care", tone: "blue", icon: "✳", title: "Beauty & care", subtitle: "Personal care and cosmetics" },
        { slug: "recreation", tone: "lilac", icon: "◎", title: "Sports & leisure", subtitle: "Books, sport and recreation" }
    ];

    let categories = [];
    let lowProducts = [];
    let multiProducts = [];
    let retailers = [];

    function categoryUrl(category) {
        const url = new URL("pages/search.html", window.location.href);
        url.searchParams.set("category_id", String(category.category_id));
        url.searchParams.set("category_name", category.name);
        return url.href;
    }

    function searchUrl(sort) {
        const url = new URL("pages/search.html", window.location.href);
        if (sort) url.searchParams.set("sort", sort);
        return url.href;
    }

    function makeQuickLink({ title, subtitle, tone, icon, href }) {
        const link = document.createElement("a");
        link.className = "home-quick-card tone-" + tone;
        link.href = href;
        const symbol = document.createElement("span");
        symbol.className = "home-quick-icon";
        symbol.setAttribute("aria-hidden", "true");
        symbol.textContent = icon;
        const copy = document.createElement("span");
        copy.className = "home-quick-copy";
        const heading = document.createElement("strong");
        heading.textContent = window.pmT?.(title) || title;
        const note = document.createElement("small");
        note.textContent = window.pmT?.(subtitle) || subtitle;
        copy.append(heading, note);
        const arrow = document.createElement("span");
        arrow.className = "home-quick-arrow";
        arrow.textContent = "↗";
        link.append(symbol, copy, arrow);
        return link;
    }

    function renderQuickLinks() {
        quickGrid.replaceChildren();
        const roots = new Map(categories
            .filter(item => item && item.parent_category_id == null)
            .map(item => [String(item.slug || ""), item]));

        quickGrid.appendChild(makeQuickLink({
            title: "Lowest prices",
            subtitle: "Browse by recorded price",
            tone: "green",
            icon: "↓",
            href: searchUrl("price_asc")
        }));
        quickGrid.appendChild(makeQuickLink({
            title: "All products",
            subtitle: "Explore the full catalogue",
            tone: "sky",
            icon: "▦",
            href: "pages/search.html"
        }));

        featured.slice(0, 4).forEach(item => {
            const category = roots.get(item.slug);
            if (category) quickGrid.appendChild(makeQuickLink({ ...item, href: categoryUrl(category) }));
        });
    }

    function renderCategories() {
        categoryGrid.replaceChildren();
        const roots = new Map(categories
            .filter(item => item && item.parent_category_id == null)
            .map(item => [String(item.slug || ""), item]));

        featured.forEach(item => {
            const category = roots.get(item.slug);
            if (!category) return;
            const link = document.createElement("a");
            link.className = "home-category-tile tone-" + item.tone;
            link.href = categoryUrl(category);

            const symbol = document.createElement("span");
            symbol.className = "home-category-symbol";
            symbol.setAttribute("aria-hidden", "true");
            symbol.textContent = item.icon;

            const copy = document.createElement("span");
            copy.className = "home-category-copy";
            const name = document.createElement("strong");
            name.textContent = window.pmCategoryName?.(category) || category.name;
            const note = document.createElement("small");
            note.textContent = window.pmT?.(item.subtitle) || item.subtitle;
            copy.append(name, note);

            const arrow = document.createElement("span");
            arrow.className = "home-category-arrow";
            arrow.textContent = "↗";
            arrow.setAttribute("aria-hidden", "true");
            link.append(symbol, copy, arrow);
            categoryGrid.appendChild(link);
        });
    }

    function renderProductGrid(grid, products) {
        grid.replaceChildren();
        products.forEach(product => grid.appendChild(createProductCard(product, "pages/product.html")));
    }

    function setStatus(element, message, hidden = false) {
        element.textContent = message;
        element.hidden = hidden;
    }

    function renderRetailers() {
        retailerRail.replaceChildren();
        const visible = retailers.filter(item =>
            item && (item.logo_url || item.logo || item.name || item.retailer_name)
        ).slice(0, 12);

        visible.forEach(retailer => {
            const name = String(retailer.name || retailer.retailer_name || "Retailer");
            const item = document.createElement("div");
            item.className = "home-retailer-item";
            const logoUrl = retailer.logo_url || retailer.logo;
            if (logoUrl) {
                try {
                    const safeUrl = new URL(logoUrl, window.location.href);
                    if (!["http:", "https:"].includes(safeUrl.protocol)) throw new Error("Unsupported logo URL");
                    const logo = document.createElement("img");
                    logo.src = safeUrl.href;
                    logo.alt = name;
                    logo.loading = "lazy";
                    logo.decoding = "async";
                    logo.addEventListener("error", () => {
                        logo.remove();
                        item.textContent = name;
                    }, { once: true });
                    item.appendChild(logo);
                } catch {
                    item.textContent = name;
                }
            } else {
                item.textContent = name;
            }
            retailerRail.appendChild(item);
        });
    }

    function updateCarouselButtons(trackId, previousId, nextId) {
        const track = document.getElementById(trackId);
        const previous = document.getElementById(previousId);
        const next = document.getElementById(nextId);
        if (!track || !previous || !next) return;
        previous.disabled = track.scrollLeft <= 2;
        next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
    }

    function renderShelves() {
        renderProductGrid(lowGrid, lowProducts);
        renderProductGrid(multiGrid, multiProducts);
        updateCarouselButtons("homeLowGrid", "homeLowPrev", "homeLowNext");
        updateCarouselButtons("homeMultiGrid", "homeMultiPrev", "homeMultiNext");
    }

    function connectCarousel(trackId, previousId, nextId) {
        const track = document.getElementById(trackId);
        const previous = document.getElementById(previousId);
        const next = document.getElementById(nextId);
        if (!track || !previous || !next) return;
        const amount = () => Math.max(230, Math.round(track.clientWidth * 0.78));
        previous.addEventListener("click", () => track.scrollBy({ left: -amount(), behavior: "smooth" }));
        next.addEventListener("click", () => track.scrollBy({ left: amount(), behavior: "smooth" }));
        track.addEventListener("scroll", () => updateCarouselButtons(trackId, previousId, nextId), { passive: true });
        window.addEventListener("resize", () => updateCarouselButtons(trackId, previousId, nextId));
    }

    async function loadHome() {
        setStatus(lowStatus, window.pmT?.("Loading products…") || "Loading products…");
        setStatus(multiStatus, window.pmT?.("Finding products…") || "Finding products…");

        const results = await Promise.allSettled([
            PriceMatchAPI.categories(),
            PriceMatchAPI.search({ limit: 24, offset: 0, sort: "price_asc" }),
            PriceMatchAPI.search({ limit: 100, offset: 0, sort: "relevance" }),
            PriceMatchAPI.retailers(),
            PriceMatchAPI.favorites().catch(() => [])
        ]);

        if (results[0].status === "fulfilled") {
            categories = results[0].value;
            renderQuickLinks();
            renderCategories();
        } else {
            quickGrid.replaceChildren();
            categoryGrid.replaceChildren();
        }

        if (results[1].status === "fulfilled") {
            lowProducts = results[1].value.products
                .filter(product => product.lowest_price !== null &&
                    product.lowest_price !== undefined &&
                    Number.isFinite(Number(product.lowest_price)))
                .slice(0, 12);
            setStatus(lowStatus,
                lowProducts.length ? "" : (window.pmT?.("No products are currently listed.") || "No products are currently listed."),
                lowProducts.length > 0);
        } else {
            setStatus(lowStatus, window.pmT?.("The product catalogue is temporarily unavailable.") ||
                "The product catalogue is temporarily unavailable.");
        }

        if (results[2].status === "fulfilled") {
            const seen = new Set();
            multiProducts = (results[2].value.products || []).filter(product => {
                const key = String(product.product_id);
                if (seen.has(key) || Number(product.retailer_count) < 2) return false;
                seen.add(key);
                return true;
            }).slice(0, 12);
            setStatus(multiStatus,
                multiProducts.length ? "" :
                    (window.pmT?.("No products with multiple retailer offers were found in this selection.") ||
                    "No products with multiple retailer offers were found in this selection."),
                multiProducts.length > 0);
        } else {
            setStatus(multiStatus, window.pmT?.("The product catalogue is temporarily unavailable.") ||
                "The product catalogue is temporarily unavailable.");
        }

        if (results[3].status === "fulfilled") {
            retailers = results[3].value;
            renderRetailers();
        } else {
            retailerRail.replaceChildren();
        }

        window.pmFavoriteIds = results[4].status === "fulfilled"
            ? new Set(results[4].value.map(product => String(product.product_id)))
            : new Set();

        renderShelves();
        requestAnimationFrame(() => {
            updateCarouselButtons("homeLowGrid", "homeLowPrev", "homeLowNext");
            updateCarouselButtons("homeMultiGrid", "homeMultiPrev", "homeMultiNext");
        });
    }

    document.addEventListener("pm:language-change", () => {
        renderQuickLinks();
        renderCategories();
        renderShelves();
    });

    document.addEventListener("pm:auth-change", async () => {
        try {
            const favorites = await PriceMatchAPI.favorites();
            window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
        } catch {
            window.pmFavoriteIds = new Set();
        }
        renderShelves();
    });

    connectCarousel("homeLowGrid", "homeLowPrev", "homeLowNext");
    connectCarousel("homeMultiGrid", "homeMultiPrev", "homeMultiNext");
    loadHome();
})();
