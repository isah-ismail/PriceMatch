/*
 * PriceMatch API client.
 * Product/catalog routes stay public. Account, favorites and alert routes
 * use the documented Bearer-token contract.
 */
window.PRICE_MATCH_API_BASE = window.PRICE_MATCH_API_BASE || "";
window.PRICE_MATCH_AUTH_ENABLED = window.PRICE_MATCH_AUTH_ENABLED === true;
window.PRICE_MATCH_REGISTRATION_ENABLED = window.PRICE_MATCH_REGISTRATION_ENABLED === true;

const PriceMatchAPI = (() => {
    const SESSION_KEY = "pricematch-auth-session";
    let memorySession = null;

    const baseUrl = () => {
        const configured = String(window.PRICE_MATCH_API_BASE || "").trim().replace(/\/+$/, "");
        if (!configured) throw new Error("The product service address has not been configured yet.");
        return configured;
    };

    function authConfiguration() {
        if (window.PRICE_MATCH_AUTH_ENABLED !== true) {
            return { enabled: false, registrationEnabled: false, googleEnabled: false, reason: "Authentication has not been enabled for this deployment yet." };
        }
        try {
            const apiIsHttps = new URL(baseUrl(), window.location.href).protocol === "https:";
            if (window.location.protocol !== "https:" || !apiIsHttps) {
                return { enabled: false, registrationEnabled: false, googleEnabled: false, reason: "Sign-in requires both the website and API to use HTTPS." };
            }
        } catch {
            return { enabled: false, registrationEnabled: false, googleEnabled: false, reason: "The secure API address is not configured." };
        }
        return {
            enabled: true,
            registrationEnabled: window.PRICE_MATCH_REGISTRATION_ENABLED === true,
            googleEnabled: window.PRICE_MATCH_GOOGLE_AUTH_ENABLED === true,
            reason: ""
        };
    }

    function readSession() {
        let session = memorySession;
        try {
            const saved = sessionStorage.getItem(SESSION_KEY);
            session = saved ? JSON.parse(saved) : session;
        } catch {
            // Use the in-memory session when browser storage is unavailable.
        }
        if (!session?.access_token || !session?.user?.id) return null;
        const expiry = session.expires_at ? Date.parse(session.expires_at) : NaN;
        if (Number.isFinite(expiry) && expiry <= Date.now()) {
            clearSession();
            return null;
        }
        memorySession = session;
        return session;
    }

    function saveSession(payload) {
        if (!payload?.access_token || !payload?.user?.id) {
            throw new Error("The sign-in response did not contain a valid session.");
        }
        const session = {
            access_token: payload.access_token,
            token_type: payload.token_type || "bearer",
            expires_at: payload.expires_at || new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
            user: payload.user
        };
        memorySession = session;
        try {
            sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
        } catch {
            // The current page can still use the in-memory session.
        }
        return session;
    }

    function clearSession() {
        memorySession = null;
        try { sessionStorage.removeItem(SESSION_KEY); } catch { /* ignore storage failures */ }
    }

    function makeError(message, code, status, details) {
        const error = new Error(message || "The Fiyatto service returned an error.");
        error.code = code || "request_failed";
        error.status = status || 0;
        error.details = details ?? null;
        return error;
    }

    function requireSession() {
        const configuration = authConfiguration();
        if (!configuration.enabled) {
            throw makeError(configuration.reason, "auth_unavailable", 0);
        }
        const session = readSession();
        if (!session) {
            throw makeError("Please sign in to use favorites and price alerts.", "auth_required", 401);
        }
        return session;
    }

    async function request(path, { method = "GET", params = {}, body, authenticated = false, signal } = {}) {
        const url = new URL(baseUrl() + path);
        Object.entries(params).forEach(([key, value]) => {
            if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
        });

        const headers = { Accept: "application/json" };
        if (body !== undefined) headers["Content-Type"] = "application/json";
        if (authenticated) {
            const session = requireSession();
            headers.Authorization = "Bearer " + session.access_token;
        }

        let response;
        try {
            response = await fetch(url, {
                method,
                headers,
                signal,
                ...(body !== undefined ? { body: JSON.stringify(body) } : {})
            });
        } catch (error) {
            if (signal?.aborted) throw error;
            throw makeError("Fiyatto could not reach the API. Check the API address and server connection.", "network_error");
        }

        if (response.status === 204) return null;

        let payload = null;
        try {
            const text = await response.text();
            payload = text ? JSON.parse(text) : null;
        } catch {
            if (response.ok) throw makeError("The Fiyatto API returned an unreadable response.", "invalid_response", response.status);
        }

        if (!response.ok) {
            const apiError = payload?.error || {};
            if (authenticated && response.status === 401) {
                const expired = readSession();
                if (expired && headers.Authorization === "Bearer " + expired.access_token) {
                    clearSession();
                    document.dispatchEvent(new CustomEvent("pm:auth-change", {detail:{user:null}}));
                }
                throw makeError(apiError.message || "Your session has expired. Please sign in again.", "auth_required", 401, apiError.details);
            }
            throw makeError(
                apiError.message || "The Fiyatto API returned an error (HTTP " + response.status + ").",
                apiError.code || "request_failed",
                response.status,
                apiError.details
            );
        }
        return payload;
    }

    async function get(path, params = {}) {
        return request(path, { params });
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
                name: first(retailer, ["name", "retailer_name", "display_name"]) || first(offer, ["retailer_name", "source_name"]) || "Retailer",
                logo_url: first(retailer, ["logo_url", "logo"]) || first(offer, ["retailer_logo_url"])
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

    function hasRecordedPrice(product) {
        const usable = value => {
            if (value === null || value === undefined || value === "") return false;
            if (typeof value === "object") value = first(value, ["amount", "price", "value", "total"]);
            const amount = Number(value);
            return Number.isFinite(amount) && amount > 0;
        };
        const offerPrices = Array.isArray(product?.offers)
            ? product.offers.map(offer => offer?.price ?? offer?.latest_price ?? offer?.current_price)
            : [];
        return [
            product?.lowest_price, product?.min_price, product?.latest_price, product?.price,
            ...offerPrices
        ].some(usable);
    }

    // Public responses only. An open tab can reuse recent results across page visits.
    const publicCacheKey = "fiyatto-public-api-v1";
    const publicCache = new Map();
    try {
        const entries = JSON.parse(sessionStorage.getItem(publicCacheKey) || "[]");
        for (const [key, entry] of entries) {
            if (entry.expiresAt > Date.now()) publicCache.set(key, entry);
        }
    } catch {
        // Storage may be blocked or contain an outdated value.
    }

    function getCachedPublicData(key) {
        const entry = publicCache.get(key);
        if (!entry || entry.expiresAt <= Date.now()) return undefined;
        return entry.data;
    }

    function cachePublicData(key, data, ttl) {
        publicCache.delete(key);
        publicCache.set(key, { data, expiresAt: Date.now() + ttl });
        if (publicCache.size > 16) publicCache.delete(publicCache.keys().next().value);
        try {
            sessionStorage.setItem(publicCacheKey, JSON.stringify([...publicCache]));
        } catch {
            // The in-memory cache still works when storage is unavailable.
        }
    }

    async function publicCatalog(path) {
        const key = baseUrl() + path;
        const cached = getCachedPublicData(key);
        if (cached !== undefined) return cached;
        const items = itemsFrom(await get(path));
        if (items.length) cachePublicData(key, items, 15 * 60 * 1000);
        return items;
    }

    let categoriesPromise;
    let retailersPromise;

    async function categories() {
        if (!categoriesPromise) {
            categoriesPromise = publicCatalog("/categories").catch(error => {
                categoriesPromise = null;
                throw error;
            });
        }
        return categoriesPromise;
    }

    async function retailers() {
        if (!retailersPromise) {
            retailersPromise = publicCatalog("/retailers").catch(error => {
                retailersPromise = null;
                throw error;
            });
        }
        return retailersPromise;
    }

    async function search({ query = "", categoryId = "", retailerId = "", brandId, minPrice, maxPrice, limit = 24, offset = 0, sort = "relevance", signal, reuseRecent = false } = {}) {
        const pageSize = Math.min(100, Math.max(1, Number(limit) || 24));
        const page = Math.floor((Math.max(0, Number(offset) || 0) / pageSize)) + 1;
        const numericCategoryId = /^\d+$/.test(String(categoryId)) ? Number(categoryId) : undefined;
        const params = { q: query, category_id: numericCategoryId, retailer_id: retailerId || undefined,
            brand_id: brandId || undefined, min_price: minPrice || undefined, max_price: maxPrice || undefined,
            page, page_size: pageSize, sort };
        const key = baseUrl() + "/products:" + JSON.stringify(params);
        if (reuseRecent) {
            const cached = getCachedPublicData(key);
            if (cached !== undefined) return cached;
        }
        const payload = await request("/products", { params, signal });
        const result = {
            products: itemsFrom(payload).map(normalizeProduct).filter(hasRecordedPrice),
            total: payload?.meta?.total_items ?? null,
            page: payload?.meta?.page ?? page,
            pageSize: payload?.meta?.page_size ?? pageSize,
            totalPages: payload?.meta?.total_pages ?? null,
            hasNext: typeof payload?.meta?.has_next === "boolean" ? payload.meta.has_next : null,
            hasPrevious: typeof payload?.meta?.has_prev === "boolean" ? payload.meta.has_prev : null
        };
        if (reuseRecent && !signal?.aborted) cachePublicData(key, result, 2 * 60 * 1000);
        return result;
    }

    async function inflationCatalog({ rawCategory = 12, categoryId } = {}) {
        return get("/inflation/catalog", {
            raw_category: rawCategory,
            category_id: categoryId
        });
    }

    async function financialServices({ qualityStatus = "clean" } = {}) {
        return get("/financial/services", { quality_status: qualityStatus });
    }

    async function product(id) {
        const payload = await get("/products/" + encodeURIComponent(id));
        return normalizeProduct(payload?.product || payload?.data || payload);
    }

    async function offers(id) {
        const payload = await get("/products/" + encodeURIComponent(id) + "/offers");
        return itemsFrom(payload).map(normalizeOffer);
    }

    async function login(email, password) {
        const configuration = authConfiguration();
        if (!configuration.enabled) throw makeError(configuration.reason, "auth_unavailable", 0);
        const payload = await request("/auth/login", { method: "POST", body: { email: String(email).trim(), password: String(password) } });
        const session = saveSession(payload);
        return session.user;
    }

    async function register(email, password, emailOptIn = false) {
        const configuration = authConfiguration();
        if (!configuration.enabled) throw makeError(configuration.reason, "auth_unavailable", 0);
        if (!configuration.registrationEnabled) {
            throw makeError("Registration is not enabled for this deployment yet.", "registration_unavailable", 0);
        }
        return request("/auth/register", {
            method: "POST",
            body: { email: String(email).trim(), password: String(password), email_opt_in: Boolean(emailOptIn) }
        });
    }

    async function googleChallenge() {
        const configuration = authConfiguration();
        if (!configuration.enabled) throw makeError(configuration.reason, "auth_unavailable", 0);
        if (!configuration.googleEnabled) {
            throw makeError("Google sign-in is not enabled for this deployment yet.", "google_auth_unavailable", 0);
        }
        return request("/auth/google/challenge", { method: "POST" });
    }

    async function googleLogin(credential, challenge) {
        const configuration = authConfiguration();
        if (!configuration.enabled) throw makeError(configuration.reason, "auth_unavailable", 0);
        if (!configuration.googleEnabled) {
            throw makeError("Google sign-in is not enabled for this deployment yet.", "google_auth_unavailable", 0);
        }
        if (!credential || !challenge) {
            throw makeError("Google sign-in could not be completed. Please try again.", "invalid_google_response", 400);
        }
        const payload = await request("/auth/google", {
            method: "POST",
            body: { credential: String(credential), challenge: String(challenge) }
        });
        return saveSession(payload).user;
    }

    function currentUser() {
        if (!authConfiguration().enabled) return null;
        return readSession()?.user || null;
    }

    function isAuthenticated() {
        return Boolean(authConfiguration().enabled && readSession());
    }

    async function me() {
        if (!authConfiguration().enabled || !readSession()) return null;
        try {
            const user = await request("/auth/me", { authenticated: true });
            const session = readSession();
            if (session) saveSession({ ...session, user });
            return user;
        } catch (error) {
            if (error.status === 401) clearSession();
            throw error;
        }
    }

    async function logout() {
        const session = readSession();
        if (!session) return;
        try {
            if (authConfiguration().enabled) await request("/auth/logout", { method: "POST", authenticated: true });
        } finally {
            clearSession();
        }
    }

    function currentUserId() {
        const user = currentUser();
        if (!user?.id) throw makeError("Please sign in to use favorites and price alerts.", "auth_required", 401);
        return user.id;
    }

    async function favorites() {
        const userId = currentUserId();
        const rows = itemsFrom(await request("/favorites", {
            params: { user_id: userId },
            authenticated: true
        }));
        const unique = new Map();
        for (const row of rows) {
            const product = normalizeProduct(row.product || row);
            if (product.product_id == null || !hasRecordedPrice(product)) continue;
            const id = String(product.product_id);
            if (!unique.has(id)) unique.set(id, product);
        }
        return [...unique.values()];
    }

    async function addFavorite(productId) {
        const userId = currentUserId();
        return request("/favorites", {
            method: "POST",
            authenticated: true,
            body: { user_id: userId, product_id: Number(productId) }
        });
    }

    async function removeFavorite(productId) {
        const userId = currentUserId();
        return request("/favorites/" + encodeURIComponent(productId), {
            method: "DELETE",
            authenticated: true,
            params: { user_id: userId }
        });
    }

    async function alerts(activeOnly = false) {
        const userId = currentUserId();
        const payload = await request("/alerts", {
            params: { user_id: userId, active_only: activeOnly },
            authenticated: true
        });
        return itemsFrom(payload);
    }

    async function createAlert({ productId, targetPrice, listingId = null, currency = "TRY" }) {
        const userId = currentUserId();
        const body = {
            user_id: userId,
            product_id: Number(productId),
            target_price: String(targetPrice),
            currency
        };
        if (listingId !== null && listingId !== undefined && listingId !== "") body.listing_id = Number(listingId);
        return request("/alerts", { method: "POST", authenticated: true, body });
    }

    async function updateAlert(alertId, isActive, targetPrice) {
        const userId = currentUserId();
        return request("/alerts/" + encodeURIComponent(alertId), {
            method: "PATCH",
            authenticated: true,
            params: { user_id: userId },
            body: { is_active: Boolean(isActive), target_price: targetPrice }
        });
    }

    async function deleteAlert(alertId) {
        const userId = currentUserId();
        return request("/alerts/" + encodeURIComponent(alertId), {
            method: "DELETE",
            authenticated: true,
            params: { user_id: userId }
        });
    }

    return {
        search, categories, retailers, brands: () => get("/brands").then(itemsFrom), inflationCatalog, financialServices, product, offers, normalizeProduct, normalizeOffer, hasRecordedPrice,
        authConfiguration, login, register, googleChallenge, googleLogin, currentUser, isAuthenticated, me, logout,
        favorites, addFavorite, removeFavorite, alerts, createAlert, updateAlert, deleteAlert
    };
})();
