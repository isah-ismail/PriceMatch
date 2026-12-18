(() => {
    const categoryGrid = document.getElementById("homeCategoryTiles");
    const featureTrack = document.getElementById("homeFeatureTrack");
    const featureDots = document.getElementById("homeFeatureDots");
    const featureViewport = document.getElementById("homeFeatureViewport");
    const mixedGrid = document.getElementById("homeMixedGrid");
    const mixedStatus = document.getElementById("homeMixedStatus");
    const retailerViewport = document.getElementById("homeRetailerViewport");
    const retailerRail = document.getElementById("homeRetailerRail");
    const retailerStatus = document.getElementById("homeRetailerStatus");
    if (!categoryGrid || !featureTrack || !featureDots || !featureViewport ||
        !mixedGrid || !mixedStatus || !retailerViewport || !retailerRail || !retailerStatus) return;

    const categoryDefinitions = [
        { slug:"electronics", hint:"Phones, computers and more" },
        { slug:"home-living", hint:"Appliances and everyday home" },
        { slug:"fashion", hint:"Clothing, shoes and accessories" },
        { slug:"groceries", hint:"Food and daily essentials" },
        { slug:"personal-care", hint:"Personal care and cosmetics" },
        { slug:"recreation", hint:"Books, sport and recreation" }
    ];

    let categories = [];
    let featuredProducts = [];
    let mixedProducts = [];
    let activeFeature = 0;
    let featureTimer = null;
    let featureTouchStart = null;
    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

    // Keep homepage category icons identical to the category-menu SVGs.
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

    function makeSafeImage(url, alt, className) {
        if (!url) return null;
        try {
            const parsed = new URL(url, window.location.href);
            if (!["http:", "https:"].includes(parsed.protocol)) return null;
            const image = document.createElement("img");
            image.className = className;
            image.src = parsed.href;
            image.alt = alt || "";
            image.loading = "lazy";
            image.decoding = "async";
            return image;
        } catch {
            return null;
        }
    }

    function makeFeatureSlide(product) {
        const slide = document.createElement("article");
        slide.className = "home-feature-slide";

        const copy = document.createElement("div");
        copy.className = "home-feature-copy";
        const label = document.createElement("span");
        label.className = "home-feature-label";
        const category = product.homeCategory || product.category;
        label.textContent = window.pmCategoryName?.(category) || category?.name ||
            window.pmT?.("From the catalogue") || "From the catalogue";

        const title = document.createElement("h3");
        title.textContent = product.name || "Product";
        const priceLabel = document.createElement("small");
        priceLabel.className = "home-feature-price-label";
        priceLabel.textContent = window.pmT?.("Latest recorded price") || "Latest recorded price";
        const price = document.createElement("strong");
        price.className = "home-feature-price";
        price.textContent = window.pmFormatPrice?.(product.lowest_price, product.currency) ||
            String(product.lowest_price ?? "");

        const actions = document.createElement("div");
        actions.className = "home-feature-actions";
        const productLink = document.createElement("a");
        productLink.className = "home-feature-primary";
        productLink.href = "pages/product.html?id=" + encodeURIComponent(product.product_id);
        productLink.textContent = window.pmT?.("Compare offers") || "Compare offers";

        const categoryLink = document.createElement("a");
        categoryLink.className = "home-feature-secondary";
        categoryLink.href = category?.category_id ? categoryUrl(category) : "pages/search.html";
        categoryLink.textContent = window.pmT?.("Explore category") || "Explore category";
        actions.append(productLink, categoryLink);
        copy.append(label, title, priceLabel, price, actions);

        const visual = document.createElement("div");
        visual.className = "home-feature-visual";
        const imageWrap = document.createElement("div");
        imageWrap.className = "home-feature-image-wrap";
        const image = makeSafeImage(product.image_url, product.name, "home-feature-image");
        if (image) {
            image.addEventListener("error", () => {
                image.remove();
                imageWrap.classList.add("has-fallback");
                imageWrap.textContent = "PM";
            }, { once:true });
            imageWrap.appendChild(image);
        } else {
            imageWrap.classList.add("has-fallback");
            imageWrap.textContent = "PM";
        }
        visual.appendChild(imageWrap);
        slide.append(copy, visual);
        return slide;
    }

    function stopFeatureTimer() {
        if (featureTimer) {
            window.clearInterval(featureTimer);
            featureTimer = null;
        }
    }

    function setFeature(index) {
        const slides = Array.from(featureTrack.children).filter(node => node.classList.contains("home-feature-slide"));
        if (!slides.length) return;
        activeFeature = (index + slides.length) % slides.length;
        featureTrack.style.transform = "translateX(-" + (activeFeature * 100) + "%)";
        featureDots.querySelectorAll("button").forEach((dot, dotIndex) => {
            dot.classList.toggle("is-active", dotIndex === activeFeature);
            dot.setAttribute("aria-current", dotIndex === activeFeature ? "true" : "false");
        });
    }

    function startFeatureTimer() {
        stopFeatureTimer();
        if (reduceMotion || featureTrack.querySelectorAll(".home-feature-slide").length < 2) return;
        featureTimer = window.setInterval(() => setFeature(activeFeature + 1), 6500);
    }

    function renderFeatureCarousel(products) {
        stopFeatureTimer();
        featureTrack.replaceChildren();
        featureDots.replaceChildren();
        if (!products.length) {
            const empty = document.createElement("p");
            empty.className = "home-feature-empty";
            empty.textContent = window.pmT?.("Featured products are not available right now.") ||
                "Featured products are not available right now.";
            featureTrack.appendChild(empty);
            return;
        }
        products.slice(0,6).forEach((product,index) => {
            featureTrack.appendChild(makeFeatureSlide(product));
            const dot = document.createElement("button");
            dot.type = "button";
            dot.className = "home-feature-dot";
            dot.setAttribute("aria-label", (window.pmT?.("Show featured product") || "Show featured product") + " " + (index + 1));
            dot.addEventListener("click", () => {
                setFeature(index);
                startFeatureTimer();
            });
            featureDots.appendChild(dot);
        });
        setFeature(0);
        startFeatureTimer();
    }

    function renderMixedProducts() {
        mixedGrid.replaceChildren();
        mixedProducts.forEach(product => mixedGrid.appendChild(createProductCard(product, "pages/product.html")));
    }

    function updateRailButtons() {
        const previous = document.getElementById("homeRetailerPrev");
        const next = document.getElementById("homeRetailerNext");
        previous.disabled = retailerViewport.scrollLeft <= 2;
        next.disabled = retailerViewport.scrollLeft + retailerViewport.clientWidth >= retailerViewport.scrollWidth - 2;
    }

    function renderRetailers(items) {
        retailerRail.replaceChildren();
        const logoRetailers = items.filter(item => item && (item.logo_url || item.logo));
        logoRetailers.forEach(retailer => {
            const name = String(retailer.name || retailer.retailer_name || "Retailer");
            const item = document.createElement("div");
            item.className = "home-retailer-item";
            item.title = name;
            const image = makeSafeImage(retailer.logo_url || retailer.logo, name + " logo", "home-retailer-logo");
            if (image) {
                image.addEventListener("error", () => {
                    image.remove();
                    item.textContent = name;
                }, { once:true });
                item.appendChild(image);
            } else {
                item.textContent = name;
            }
            retailerRail.appendChild(item);
        });

        retailerStatus.hidden = logoRetailers.length > 0;
        retailerStatus.textContent = logoRetailers.length
            ? ""
            : (window.pmT?.("Retailer logos are not available right now.") || "Retailer logos are not available right now.");
        requestAnimationFrame(updateRailButtons);
    }

    function connectRetailerRail() {
        const previous = document.getElementById("homeRetailerPrev");
        const next = document.getElementById("homeRetailerNext");
        const amount = () => Math.max(240, Math.round(retailerViewport.clientWidth * 0.72));
        previous.addEventListener("click", () => retailerViewport.scrollBy({ left:-amount(), behavior:"smooth" }));
        next.addEventListener("click", () => retailerViewport.scrollBy({ left:amount(), behavior:"smooth" }));
        retailerViewport.addEventListener("scroll", updateRailButtons, { passive:true });
        retailerViewport.addEventListener("keydown", event => {
            if (event.key === "ArrowRight") retailerViewport.scrollBy({ left:amount(), behavior:"smooth" });
            if (event.key === "ArrowLeft") retailerViewport.scrollBy({ left:-amount(), behavior:"smooth" });
        });
        window.addEventListener("resize", updateRailButtons);
    }

    async function loadHome() {
        mixedStatus.hidden = false;
        mixedStatus.textContent = window.pmT?.("Finding products…") || "Finding products…";
        retailerStatus.hidden = false;
        retailerStatus.textContent = window.pmT?.("Loading retailer logos…") || "Loading retailer logos…";

        const initial = await Promise.allSettled([
            PriceMatchAPI.categories(),
            PriceMatchAPI.retailers(),
            PriceMatchAPI.favorites().catch(() => [])
        ]);

        categories = initial[0].status === "fulfilled" ? initial[0].value : [];
        renderCategories();

        const roots = new Map(categories
            .filter(category => category && category.parent_category_id == null)
            .map(category => [String(category.slug || ""), category]));
        const selectedCategories = categoryDefinitions
            .map(definition => roots.get(definition.slug))
            .filter(Boolean);

        const results = await Promise.allSettled(selectedCategories.map(category =>
            PriceMatchAPI.search({
                categoryId:category.category_id,
                limit:12,
                offset:0,
                sort:"relevance"
            })
        ));

        const seen = new Set();
        mixedProducts = [];
        featuredProducts = [];

        results.forEach((result,index) => {
            if (result.status !== "fulfilled") return;
            const sourceCategory = selectedCategories[index];
            const products = (result.value.products || []).filter(product => {
                const validPrice = product.lowest_price !== null &&
                    product.lowest_price !== undefined &&
                    Number.isFinite(Number(product.lowest_price));
                const key = String(product.product_id);
                if (!validPrice || seen.has(key)) return false;
                seen.add(key);
                return true;
            });

            const mixedFromCategory = products.slice(0,2);
            mixedProducts.push(...mixedFromCategory);

            const visualProduct = products.find(product => product.image_url);
            if (visualProduct) {
                featuredProducts.push({
                    ...visualProduct,
                    homeCategory:sourceCategory
                });
            }
        });

        renderFeatureCarousel(featuredProducts);
        renderMixedProducts();
        mixedStatus.hidden = mixedProducts.length > 0;
        mixedStatus.textContent = mixedProducts.length
            ? ""
            : (window.pmT?.("No products are currently available in this selection.") ||
                "No products are currently available in this selection.");

        if (initial[1].status === "fulfilled") {
            renderRetailers(initial[1].value);
        } else {
            retailerRail.replaceChildren();
            retailerStatus.hidden = false;
            retailerStatus.textContent = window.pmT?.("Retailer logos could not be loaded.") ||
                "Retailer logos could not be loaded.";
        }

        window.pmFavoriteIds = initial[2].status === "fulfilled"
            ? new Set(initial[2].value.map(product => String(product.product_id)))
            : new Set();
        renderMixedProducts();
    }

    document.addEventListener("pm:language-change", () => {
        renderCategories();
        renderFeatureCarousel(featuredProducts);
        renderMixedProducts();
    });
    document.addEventListener("pm:auth-change", async () => {
        try {
            const favorites = await PriceMatchAPI.favorites();
            window.pmFavoriteIds = new Set(favorites.map(product => String(product.product_id)));
        } catch {
            window.pmFavoriteIds = new Set();
        }
        renderMixedProducts();
    });

    document.getElementById("homeFeaturePrev")?.addEventListener("click", () => {
        setFeature(activeFeature - 1);
        startFeatureTimer();
    });
    document.getElementById("homeFeatureNext")?.addEventListener("click", () => {
        setFeature(activeFeature + 1);
        startFeatureTimer();
    });
    featureViewport.addEventListener("mouseenter", stopFeatureTimer);
    featureViewport.addEventListener("mouseleave", startFeatureTimer);
    featureViewport.addEventListener("focusin", stopFeatureTimer);
    featureViewport.addEventListener("focusout", event => {
        if (!featureViewport.contains(event.relatedTarget)) startFeatureTimer();
    });
    featureViewport.addEventListener("keydown", event => {
        if (event.key === "ArrowRight") { setFeature(activeFeature + 1); startFeatureTimer(); }
        if (event.key === "ArrowLeft") { setFeature(activeFeature - 1); startFeatureTimer(); }
    });
    featureViewport.addEventListener("touchstart", event => {
        featureTouchStart = event.changedTouches[0]?.clientX ?? null;
        stopFeatureTimer();
    }, { passive:true });
    featureViewport.addEventListener("touchend", event => {
        if (featureTouchStart === null) { startFeatureTimer(); return; }
        const delta = featureTouchStart - (event.changedTouches[0]?.clientX ?? featureTouchStart);
        if (Math.abs(delta) > 45) setFeature(activeFeature + (delta > 0 ? 1 : -1));
        featureTouchStart = null;
        startFeatureTimer();
    }, { passive:true });
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) stopFeatureTimer();
        else startFeatureTimer();
    });

    connectRetailerRail();
    loadHome();
})();
