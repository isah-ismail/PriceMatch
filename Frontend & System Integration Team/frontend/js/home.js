(() => {
    const grid = document.getElementById("homeProductGrid");
    const status = document.getElementById("homeProductsStatus");
    if (!grid || !status) return;
    let catalogueProducts = [];

    function renderProducts() {
        grid.replaceChildren();
        catalogueProducts.forEach(product => grid.appendChild(createProductCard(product, "pages/product.html")));
    }

    async function loadCatalogue() {
        status.hidden = false;
        status.textContent = window.pmT?.("Loading products…") || "Loading products…";
        try {
            const [result, favoriteProducts] = await Promise.all([
                PriceMatchAPI.search({ limit:4, offset:0, sort:"relevance" }),
                PriceMatchAPI.favorites().catch(() => [])
            ]);
            catalogueProducts = Array.isArray(result.products) ? result.products.slice(0,4) : [];
            window.pmFavoriteIds = new Set(favoriteProducts.map(product => String(product.product_id)));
            if (!catalogueProducts.length) {
                status.textContent = window.pmT?.("No products are currently listed.") || "No products are currently listed.";
                return;
            }
            status.hidden = true;
            renderProducts();
        } catch {
            status.hidden = false;
            status.textContent = window.pmT?.("The product catalogue is temporarily unavailable.") || "The product catalogue is temporarily unavailable.";
        }
    }

    document.addEventListener("pm:language-change", () => {
        if (catalogueProducts.length) renderProducts();
        else status.textContent = window.pmT?.("Loading products…") || "Loading products…";
    });
    document.addEventListener("pm:auth-change", async () => {
        try {
            const favoriteProducts = await PriceMatchAPI.favorites();
            window.pmFavoriteIds = new Set(favoriteProducts.map(product => String(product.product_id)));
        } catch {
            window.pmFavoriteIds = new Set();
        }
        if (catalogueProducts.length) renderProducts();
    });
    loadCatalogue();
})();
