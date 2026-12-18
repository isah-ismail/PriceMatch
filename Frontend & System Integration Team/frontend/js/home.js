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
        { slug:"electronics", icon:"▣", hint:"Phones, computers and more" },
        { slug:"home-living", icon:"⌂", hint:"Appliances and everyday home" },
        { slug:"fashion", icon:"◇", hint:"Clothing, shoes and accessories" },
        { slug:"groceries", icon:"▤", hint:"Food and daily essentials" },
        { slug:"personal-care", icon:"✳", hint:"Personal care and cosmetics" },
        { slug:"recreation", icon:"◎", hint:"Books, sport and recreation" }
    ];

    let categories = [];
    let featuredProducts = [];
    let mixedProducts = [];
    let activeFeature = 0;
    let featureTimer = null;
    let featureTouchStart = null;
    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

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
            symbol.className = "home-category-symbol";
            symbol.setAttribute("aria-hidden", "true");
            symbol.textContent = definition.icon;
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
        const caption = document.createElement("span");
        caption.textContent = window.pmT?.("Product from the catalogue") || "Product from the catalogue";
        visual.append(imageWrap, caption);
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
