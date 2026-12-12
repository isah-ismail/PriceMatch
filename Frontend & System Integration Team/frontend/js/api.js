/*
 * The deployed service address is supplied at deployment time by a small
 * config script that sets window.PRICE_MATCH_API_BASE to the API /api/v1 URL.
 * Do not put the database host or credentials in this file.
 */
window.PRICE_MATCH_API_BASE = window.PRICE_MATCH_API_BASE || "";

const PriceMatchAPI = (() => {
    const baseUrl = () => {
        const configured = String(window.PRICE_MATCH_API_BASE || "").trim().replace(/\/+$/, "");
        if (!configured) throw new Error("The product service address has not been configured yet.");
        return configured;
    };

    async function get(path, params = {}) {
        const url = new URL(baseUrl() + path);
        Object.entries(params).forEach(([key, value]) => {
            if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
        });

        let response;
        try {
            response = await fetch(url, { headers: { Accept: "application/json" } });
        } catch {
            throw new Error("PriceMatch could not reach the product service. Check the API address and server connection.");
        }
        if (!response.ok) {
            let apiMessage = "";
            try {
                const payload = await response.json();
                apiMessage = payload?.error?.message || "";
            } catch {
                // The service may return an empty or non-JSON error response.
            }
            if (response.status === 401 || response.status === 403) {
                throw new Error(apiMessage || "The product service requires access that is not configured yet.");
            }
            if (response.status === 404) throw new Error(apiMessage || "The requested product or API route was not found.");
            throw new Error(apiMessage || "The product service returned an error (HTTP " + response.status + "). Please try again later.");
        }
        try {
            return await response.json();
        } catch {
            throw new Error("The product service returned an unreadable response.");
        }
    }

    function itemsFrom(payload) {
        if (Array.isArray(payload)) return payload;
        for (const key of ["items", "results", "products", "offers", "listings", "data"]) {
            if (Array.isArray(payload?.[key])) return payload[key];
        }
        if (Array.isArray(payload?.data?.items)) return payload.data.items;
        return [];
    }

    function first(source, keys) {
        for (const key of keys) {
            if (source?.[key] !== undefined && source[key] !== null) return source[key];
        }
        return null;
    }

    function normalizeOffer(offer) {
        const retailer = offer.retailer || {};
        return {
            ...offer,
            offer_id: first(offer, ["offer_id", "listing_id", "id"]),
            retailer: {
                ...retailer,
                retailer_id: first(retailer, ["retailer_id", "id"]) ?? first(offer, ["retailer_id", "source_id"]),
                name: first(retailer, ["name", "retailer_name", "display_name"]) || first(offer, ["retailer_name", "source_name"]) || "Retailer"
            },
            price: first(offer, ["price", "latest_price", "current_price"]),
            currency: first(offer, ["currency"]) || "TRY",
            product_url: first(offer, ["product_url", "source_url", "url"]),
            in_stock: first(offer, ["in_stock", "available"]) ?? (offer.stock_status === "in_stock" ? true : offer.stock_status === "out_of_stock" ? false : null),
            stock_status: first(offer, ["stock_status"]) || (offer.in_stock === true ? "in_stock" : offer.in_stock === false ? "out_of_stock" : "unknown"),
            price_date: first(offer, ["price_date", "observed_at", "last_updated"]),
            price_source: first(offer, ["price_source", "source"]),
            is_lowest: offer.is_lowest === true
        };
    }

    function normalizeProduct(product) {
        const category = product.category || {};
        const brand = product.brand || {};
        const offers = itemsFrom(product.offers || product.listings || []);
        return {
            ...product,
            product_id: first(product, ["product_id", "id"]),
            name: first(product, ["name", "title"]) || "Unnamed product",
            brand: typeof brand === "string" ? { name: brand } : { ...brand, name: brand.name || product.brand_name || null },
            category: typeof category === "string" ? { name: category } : { ...category, name: category.name || product.category_name || null },
            model: first(product, ["model", "model_code"]),
            variant: first(product, ["variant", "variant_name", "specification"]),
            image_url: first(product, ["image_url", "image"]),
            lowest_price: first(product, ["lowest_price", "min_price", "latest_price"]),
            stock_status: first(product, ["stock_status"]),
            currency: first(product, ["currency"]) || "TRY",
            offers: offers.map(normalizeOffer),
            offer_count: first(product, ["offer_count", "listing_count"]) ?? offers.length,
            retailer_count: first(product, ["retailer_count", "seller_count"]) ?? new Set(offers.map(offer => offer.retailer_id || offer.retailer?.name)).size
        };
    }

    let categoriesPromise;

    async function categories() {
        if (!categoriesPromise) {
            categoriesPromise = get("/categories").then(itemsFrom).catch(error => {
                categoriesPromise = null;
                throw error;
            });
        }
        return categoriesPromise;
    }

    async function search({ query = "", categoryId = "", limit = 24, offset = 0, sort = "relevance" } = {}) {
        const pageSize = Math.min(100, Math.max(1, Number(limit) || 24));
        const page = Math.floor((Math.max(0, Number(offset) || 0) / pageSize)) + 1;
        const numericCategoryId = /^\d+$/.test(String(categoryId)) ? Number(categoryId) : undefined;
        const payload = await get("/products", { q: query, category_id: numericCategoryId, page, page_size: pageSize, sort });
        return {
            products: itemsFrom(payload).map(normalizeProduct),
            total: payload?.meta?.total_items ?? null,
            page: payload?.meta?.page ?? page,
            pageSize: payload?.meta?.page_size ?? pageSize,
            totalPages: payload?.meta?.total_pages ?? null,
            hasNext: typeof payload?.meta?.has_next === "boolean" ? payload.meta.has_next : null,
            hasPrevious: typeof payload?.meta?.has_prev === "boolean" ? payload.meta.has_prev : null
        };
    }

    async function product(id) {
        const payload = await get("/products/" + encodeURIComponent(id));
        return normalizeProduct(payload?.product || payload?.data || payload);
    }

    async function offers(id) {
        const payload = await get("/products/" + encodeURIComponent(id) + "/offers");
        return itemsFrom(payload).map(normalizeOffer);
    }

    function userKey() {
        let key = localStorage.getItem("pricematch-user-key");
        if (!key) {
            key = crypto.randomUUID ? crypto.randomUUID() : "pm-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
            localStorage.setItem("pricematch-user-key", key);
        }
        return key;
    }

    async function favorites() {
        const url = new URL(baseUrl() + "/favorites");
        url.searchParams.set("user_key", userKey());
        return itemsFrom(await favoriteRequest(url.toString(), "GET")).map(item => normalizeProduct(item.product || item));
    }

    async function favoriteRequest(url, method, body) {
        let response;
        try {
            response = await fetch(url, { method, headers: { Accept: "application/json", ...(body ? { "Content-Type": "application/json" } : {}) }, ...(body ? { body: JSON.stringify(body) } : {}) });
        } catch { throw new Error("PriceMatch could not reach the favorites service."); }
        if (!response.ok) {
            let message = "";
            try {
                const payload = await response.json();
                message = payload?.error?.message || "";
                if (response.status === 422 && payload?.error?.details?.some(detail => detail.field === "user_id")) {
                    throw new Error("Favorites are unavailable because the server still expects the legacy user_id parameter.");
                }
            } catch (error) { if (error instanceof Error && error.message.startsWith("Favorites are unavailable")) throw error; }
            throw new Error(message || "The favorites service returned an error (HTTP " + response.status + ").");
        }
        return response.status === 204 ? null : response.json();
    }

    async function addFavorite(productId) {
        return favoriteRequest(baseUrl() + "/favorites", "POST", { user_key: userKey(), product_id: Number(productId) });
    }

    async function removeFavorite(productId) {
        const url = new URL(baseUrl() + "/favorites/" + encodeURIComponent(productId));
        url.searchParams.set("user_key", userKey());
        return favoriteRequest(url.toString(), "DELETE");
    }

    return { search, categories, product, offers, normalizeProduct, favorites, addFavorite, removeFavorite };
})();
