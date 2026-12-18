(() => {
    const categoryGrid = document.getElementById("homeCategoryTiles");
    const lowGrid = document.getElementById("homeLowGrid");
    const lowStatus = document.getElementById("homeLowStatus");
    const multiGrid = document.getElementById("homeMultiGrid");
    const multiStatus = document.getElementById("homeMultiStatus");
    const spotlight = document.getElementById("homeSpotlightProduct");
    const spotlightImage = document.getElementById("homeSpotlightImage");
    const spotlightName = document.getElementById("homeSpotlightName");
    const spotlightPrice = document.getElementById("homeSpotlightPrice");
    const spotlightLink = document.getElementById("homeSpotlightLink");
    if (!categoryGrid || !lowGrid || !lowStatus || !multiGrid || !multiStatus) return;

    const categoryPresentation = [
        { slug: "electronics", icon: "▣", tone: "violet", hint: "Phones, computers and tech" },
        { slug: "home-living", icon: "⌂", tone: "mint", hint: "Appliances and everyday home" },
        { slug: "fashion", icon: "◇", tone: "coral", hint: "Clothing, shoes and more" },
        { slug: "groceries", icon: "▤", tone: "amber", hint: "Food and daily essentials" },
        { slug: "personal-care", icon: "✳", tone: "blue", hint: "Beauty and personal care" },
        { slug: "recreation", icon: "◎", tone: "lilac", hint: "Sports, books and leisure" }
    ];

    let categories = [];
    let lowProducts = [];
    let multiProducts = [];

    function categoryUrl(category) {
        const url = new URL("pages/search.html", window.location.href);
        url.searchParams.set("category_id", String(category.category_id));
        url.searchParams.set("category_name", category.name);
        return url.href;
    }

    function renderCategories() {
        categoryGrid.replaceChildren();
        const roots = new Map(categories
            .filter(item => item && item.parent_category_id == null)
            .map(item => [String(item.slug || ""), item]));

        categoryPresentation.forEach((presentation, index) => {
            const category = roots.get(presentation.slug);
            if (!category) return;
            const link = document.createElement("a");
            link.className = "home-category-tile tone-" + presentation.tone;
            link.href = categoryUrl(category);

            const symbol = document.createElement("span");
            symbol.className = "home-category-symbol";
            symbol.setAttribute("aria-hidden", "true");
            symbol.textContent = presentation.icon;

            const copy = document.createElement("span");
            copy.className = "home-category-copy";
            const name = document.createElement("strong");
            name.textContent = window.pmCategoryName?.(category) || category.name;
            const note = document.createElement("small");
            note.textContent = window.pmT?.(presentation.hint) || presentation.hint;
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

    function renderSpotlight() {
        if (!spotlight || !lowProducts.length) {
            if (spotlight) spotlight.hidden = true;
            return;
        }
        const product = lowProducts[0];
        spotlight.hidden = false;
        spotlightName.textContent = product.name || window.pmT?.("Product") || "Product";
        spotlightPrice.textContent = window.pmFormatPrice?.(product.lowest_price, product.currency) ||
            String(product.lowest_price ?? "");
        spotlightLink.href = "pages/product.html?id=" + encodeURIComponent(product.product_id);
        spotlightImage.replaceChildren();
        if (product.image_url) {
            try {
                const imageUrl = new URL(product.image_url, window.location.href);
                if (imageUrl.protocol === "http:" || imageUrl.protocol === "https:") {
                    const image = document.createElement("img");
                    image.src = imageUrl.toString();
                    image.alt = product.name || "Product image";
                    image.loading = "lazy";
                    image.decoding = "async";
                    image.addEventListener("error", () => {
                        spotlightImage.textContent = "▣";
                    }, { once: true });
                    spotlightImage.appendChild(image);
                    return;
                }
            } catch {
                // Keep the category placeholder if the image URL is malformed.
            }
        }
        spotlightImage.textContent = "▣";
    }

    function setStatus(element, message, hidden = false) {
        element.textContent = message;
        element.hidden = hidden;
    }

    async function loadHome() {
        setStatus(lowStatus, window.pmT?.("Loading products…") || "Loading products…");
        setStatus(multiStatus, window.pmT?.("Finding products…") || "Finding products…");

        const results = await Promise.allSettled([
            PriceMatchAPI.categories(),
            PriceMatchAPI.search({ limit: 8, offset: 0, sort: "price_asc" }),
            PriceMatchAPI.search({ limit: 24, offset: 0, sort: "relevance" }),
            PriceMatchAPI.favorites().catch(() => [])
        ]);

        if (results[0].status === "fulfilled") {
            categories = results[0].value;
            renderCategories();
        } else {
            categoryGrid.replaceChildren();
            setStatus(lowStatus, window.pmT?.("Some homepage sections could not be loaded.") || "Some homepage sections could not be loaded.");
        }

        if (results[1].status === "fulfilled") {
            lowProducts = results[1].value.products.slice(0, 8);
            renderProductGrid(lowGrid, lowProducts);
            setStatus(lowStatus,
                lowProducts.length ? "" : (window.pmT?.("No products are currently listed.") || "No products are currently listed."),
                lowProducts.length > 0);
        } else {
            setStatus(lowStatus, window.pmT?.("The product catalogue is temporarily unavailable.") || "The product catalogue is temporarily unavailable.");
        }

        if (results[2].status === "fulfilled") {
            const candidates = results[2].value.products || [];
            const seen = new Set();
            multiProducts = candidates.filter(product => {
                const key = String(product.product_id);
                if (seen.has(key) || Number(product.retailer_count) < 2) return false;
                seen.add(key);
                return true;
            }).slice(0, 8);
            renderProductGrid(multiGrid, multiProducts);
            if (multiProducts.length) {
                setStatus(multiStatus, "", true);
            } else {
                setStatus(multiStatus, window.pmT?.("No products with multiple retailer offers were found in this selection.") ||
                    "No products with multiple retailer offers were found in this selection.");
            }
        } else {
            setStatus(multiStatus, window.pmT?.("The product catalogue is temporarily unavailable.") || "The product catalogue is temporarily unavailable.");
        }

        if (results[3].status === "fulfilled") {
            window.pmFavoriteIds = new Set(results[3].value.map(product => String(product.product_id)));
        } else {
            window.pmFavoriteIds = new Set();
        }
        renderProductGrid(lowGrid, lowProducts);
        renderProductGrid(multiGrid, multiProducts);
        renderSpotlight();
    }

    document.addEventListener("pm:language-change", () => {
        renderCategories();
        renderProductGrid(lowGrid, lowProducts);
        renderProductGrid(multiGrid, multiProducts);
        renderSpotlight();
    });

    document.addEventListener("pm:auth-change", async () => {
        try {
            const favorites = await PriceMatchAPI.favorites();
            window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
        } catch {
            window.pmFavoriteIds = new Set();
        }
        renderProductGrid(lowGrid, lowProducts);
        renderProductGrid(multiGrid, multiProducts);
        renderSpotlight();
    });

    loadHome();
})();
