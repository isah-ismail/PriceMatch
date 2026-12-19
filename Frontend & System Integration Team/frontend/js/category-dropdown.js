(() => {
    const menu = document.querySelector(".category-menu");
    const toggle = document.getElementById("categoryToggle");
    const panel = document.getElementById("categoryPanel");
    const options = panel?.querySelector(".category-options");
    if (!menu || !toggle || !panel || !options) return;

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

    function makeCategoryIcon(rootId) {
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
        svg.innerHTML = categoryIconMarkup[rootId] || '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M8 12h8"/>';
        return svg;
    }

    function makeExpandIcon() {
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", "0 0 16 16");
        svg.setAttribute("width", "16");
        svg.setAttribute("height", "16");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "1.7");
        svg.setAttribute("stroke-linecap", "round");
        svg.setAttribute("stroke-linejoin", "round");
        svg.setAttribute("aria-hidden", "true");
        svg.innerHTML = '<path d="m4 6 4 4 4-4"/>';
        return svg;
    }
    // Exact 88-category snapshot supplied for deployment fallback; the API remains primary.
    const fallbackCategories = [{"category_id":101,"name":"Groceries","slug":"groceries","parent_category_id":null},{"category_id":137,"name":"Non-alcoholic Beverages","slug":"beverages","parent_category_id":101},{"category_id":138,"name":"Food","slug":"food","parent_category_id":101},{"category_id":100,"name":"Alcohol & Tobacco","slug":"alcohol-tobacco","parent_category_id":null},{"category_id":135,"name":"Tobacco","slug":"tobacco","parent_category_id":100},{"category_id":136,"name":"Alcoholic Beverages","slug":"alcohol","parent_category_id":100},{"category_id":99,"name":"Fashion","slug":"fashion","parent_category_id":null},{"category_id":133,"name":"Footwear","slug":"footwear","parent_category_id":99},{"category_id":160,"name":"Children's Footwear","slug":"childrens-footwear","parent_category_id":133},{"category_id":161,"name":"Women's Footwear","slug":"womens-footwear","parent_category_id":133},{"category_id":162,"name":"Men's Footwear","slug":"mens-footwear","parent_category_id":133},{"category_id":134,"name":"Clothing","slug":"clothing","parent_category_id":99},{"category_id":163,"name":"Dresses","slug":"dresses","parent_category_id":134},{"category_id":164,"name":"Women's Trousers","slug":"womens-trousers","parent_category_id":134},{"category_id":165,"name":"Men's Trousers","slug":"mens-trousers","parent_category_id":134},{"category_id":166,"name":"Women's Sweaters","slug":"womens-sweaters","parent_category_id":134},{"category_id":167,"name":"Men's Sweaters","slug":"mens-sweaters","parent_category_id":134},{"category_id":168,"name":"Women's Shirts","slug":"womens-shirts","parent_category_id":134},{"category_id":169,"name":"Men's Shirts","slug":"mens-shirts","parent_category_id":134},{"category_id":170,"name":"Women's T-Shirts","slug":"womens-tshirts","parent_category_id":134},{"category_id":171,"name":"Men's T-Shirts","slug":"mens-tshirts","parent_category_id":134},{"category_id":98,"name":"Housing & Utilities","slug":"housing","parent_category_id":null},{"category_id":131,"name":"Energy & Fuel","slug":"utilities","parent_category_id":98},{"category_id":132,"name":"Rent","slug":"rent","parent_category_id":98},{"category_id":97,"name":"Home & Living","slug":"home-living","parent_category_id":null},{"category_id":127,"name":"Household Maintenance","slug":"cleaning","parent_category_id":97},{"category_id":128,"name":"Home Appliances","slug":"appliances","parent_category_id":97},{"category_id":129,"name":"Home Textiles","slug":"home-textiles","parent_category_id":97},{"category_id":130,"name":"Furniture","slug":"furniture","parent_category_id":97},{"category_id":96,"name":"Health","slug":"health","parent_category_id":null},{"category_id":125,"name":"Outpatient Services","slug":"health-services","parent_category_id":96},{"category_id":126,"name":"Medicines & Health Products","slug":"health-products","parent_category_id":96},{"category_id":95,"name":"Vehicles & Transport","slug":"transport","parent_category_id":null},{"category_id":122,"name":"Bicycles","slug":"bicycles","parent_category_id":95},{"category_id":123,"name":"Motorcycles","slug":"motorcycles","parent_category_id":95},{"category_id":124,"name":"Cars","slug":"cars","parent_category_id":95},{"category_id":158,"name":"Used Cars","slug":"used-cars","parent_category_id":124},{"category_id":159,"name":"New Cars","slug":"new-cars","parent_category_id":124},{"category_id":174,"name":"Electric Cars","slug":"electric-cars","parent_category_id":159},{"category_id":175,"name":"Hybrid Cars","slug":"hybrid-cars","parent_category_id":159},{"category_id":176,"name":"Petrol Cars","slug":"petrol-cars","parent_category_id":159},{"category_id":94,"name":"Electronics & Communication","slug":"electronics","parent_category_id":null},{"category_id":116,"name":"Communication Services","slug":"communication-services","parent_category_id":94},{"category_id":117,"name":"Accessories","slug":"electronics-accessories","parent_category_id":94},{"category_id":118,"name":"Audio & Video","slug":"audio-video","parent_category_id":94},{"category_id":151,"name":"Audio-Video Equipment","slug":"audio-video-equipment","parent_category_id":118},{"category_id":152,"name":"Televisions","slug":"televisions","parent_category_id":118},{"category_id":119,"name":"Computer Peripherals","slug":"computer-peripherals","parent_category_id":94},{"category_id":120,"name":"Computers & Tablets","slug":"computers","parent_category_id":94},{"category_id":153,"name":"Tablets","slug":"tablets","parent_category_id":120},{"category_id":154,"name":"Desktops","slug":"desktops","parent_category_id":120},{"category_id":155,"name":"Laptops","slug":"laptops","parent_category_id":120},{"category_id":121,"name":"Mobile Phones","slug":"mobile-phones","parent_category_id":94},{"category_id":156,"name":"Feature Phones","slug":"feature-phones","parent_category_id":121},{"category_id":157,"name":"Smartphones","slug":"smartphones","parent_category_id":121},{"category_id":93,"name":"Sports, Recreation & Culture","slug":"recreation","parent_category_id":null},{"category_id":110,"name":"Package Holidays","slug":"holidays","parent_category_id":93},{"category_id":111,"name":"Books & Stationery","slug":"books-stationery","parent_category_id":93},{"category_id":112,"name":"Cultural Services","slug":"cultural-services","parent_category_id":93},{"category_id":113,"name":"Recreational Services","slug":"recreational-services","parent_category_id":93},{"category_id":114,"name":"Pets & Garden","slug":"pets-garden","parent_category_id":93},{"category_id":115,"name":"Recreational Goods","slug":"recreational-goods","parent_category_id":93},{"category_id":92,"name":"Education","slug":"education","parent_category_id":null},{"category_id":107,"name":"Higher Education","slug":"higher-education","parent_category_id":92},{"category_id":108,"name":"Secondary Education","slug":"secondary-education","parent_category_id":92},{"category_id":109,"name":"Primary & Early Education","slug":"primary-education","parent_category_id":92},{"category_id":91,"name":"Restaurants & Accommodation","slug":"restaurants-accommodation","parent_category_id":null},{"category_id":105,"name":"Accommodation","slug":"accommodation","parent_category_id":91},{"category_id":149,"name":"University Dormitories","slug":"dormitories","parent_category_id":105},{"category_id":172,"name":"Public Dormitories","slug":"public-dormitories","parent_category_id":149},{"category_id":173,"name":"Private Dormitories","slug":"private-dormitories","parent_category_id":149},{"category_id":150,"name":"Hotels","slug":"hotels","parent_category_id":105},{"category_id":106,"name":"Restaurants","slug":"restaurants","parent_category_id":91},{"category_id":90,"name":"Insurance & Finance","slug":"finance","parent_category_id":null},{"category_id":103,"name":"Banking Services","slug":"banking","parent_category_id":90},{"category_id":146,"name":"Money Transfer Fees","slug":"transfer-fees","parent_category_id":103},{"category_id":147,"name":"Other Banking Fees","slug":"banking-fees","parent_category_id":103},{"category_id":148,"name":"Credit Card Annual Fees","slug":"credit-card-fees","parent_category_id":103},{"category_id":104,"name":"Insurance","slug":"insurance","parent_category_id":90},{"category_id":89,"name":"Personal Care & Other Services","slug":"personal-care","parent_category_id":null},{"category_id":102,"name":"Beauty & Personal Care","slug":"beauty","parent_category_id":89},{"category_id":139,"name":"Personal Care Appliances","slug":"personal-care-appliances","parent_category_id":102},{"category_id":140,"name":"Oral Care","slug":"oral-care","parent_category_id":102},{"category_id":141,"name":"Sun Care","slug":"sun-care","parent_category_id":102},{"category_id":142,"name":"Hair Care","slug":"hair-care","parent_category_id":102},{"category_id":143,"name":"Deodorants","slug":"deodorants","parent_category_id":102},{"category_id":144,"name":"Perfumes","slug":"perfumes","parent_category_id":102},{"category_id":145,"name":"Cosmetics","slug":"cosmetics","parent_category_id":102}];
    const status = document.createElement("p");
    status.className = "category-load-error";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    status.hidden = true;
    options.after(status);

    panel.style.maxHeight = "70vh";
    panel.style.overflowY = "auto";
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", window.pmT?.("Product categories") || "Product categories");
    const backdrop = document.createElement("button");
    backdrop.className = "category-backdrop";
    backdrop.type = "button";
    backdrop.tabIndex = -1;
    backdrop.setAttribute("aria-label", window.pmT?.("Close category menu") || "Close category menu");
    backdrop.hidden = true;
    document.body.insertBefore(backdrop, document.body.firstChild);

    const isOpen = () => toggle.getAttribute("aria-expanded") === "true";
    const focusableOptions = () => Array.from(panel.querySelectorAll("a.category-option, button.category-expand"))
        .filter(element => !element.closest("[hidden]"));

    function clearMobilePanelPosition() {
        ["position", "top", "left", "right", "width"].forEach(property => panel.style.removeProperty(property));
        panel.style.maxHeight = "70vh";
    }

    function positionMobilePanel() {
        if (!window.matchMedia("(max-width: 620px)").matches) {
            clearMobilePanelPosition();
            return;
        }

        const viewportWidth = document.documentElement.clientWidth;
        const viewportHeight = window.innerHeight;
        const margin = 12;
        const width = Math.min(370, Math.max(0, viewportWidth - margin * 2));
        const triggerRect = toggle.getBoundingClientRect();
        let top = Math.max(8, Math.min(triggerRect.bottom + 8, viewportHeight - 180));
        let bottomLimit = viewportHeight - margin;

        // Keep the open menu clear of the fixed cookie banner when it is visible.
        const cookieBanner = document.querySelector(".cookie-consent-banner");
        if (cookieBanner) {
            const bannerRect = cookieBanner.getBoundingClientRect();
            const bannerStyle = window.getComputedStyle(cookieBanner);
            if (bannerStyle.display !== "none" && bannerStyle.visibility !== "hidden" && bannerRect.height > 0) {
                bottomLimit = Math.min(bottomLimit, bannerRect.top - margin);
            }
        }

        const maxHeight = Math.max(160, Math.min(620, viewportHeight * 0.7, bottomLimit - top));
        if (top + maxHeight > bottomLimit) top = Math.max(8, bottomLimit - maxHeight);
        const maxLeft = Math.max(margin, viewportWidth - width - margin);
        const left = Math.max(margin, Math.min(triggerRect.left, maxLeft));

        panel.style.position = "fixed";
        panel.style.top = top + "px";
        panel.style.left = left + "px";
        panel.style.right = "auto";
        panel.style.width = width + "px";
        panel.style.maxHeight = maxHeight + "px";
    }

    function setOpen(open, focusTarget) {
        toggle.setAttribute("aria-expanded", String(open));
        panel.hidden = !open;
        backdrop.hidden = !open;
        if (open) positionMobilePanel();
        else clearMobilePanelPosition();
        if (open && focusTarget === "first") focusableOptions()[0]?.focus();
        else if (open && focusTarget === "last") focusableOptions().at(-1)?.focus();
        else if (!open && focusTarget === "toggle") toggle.focus();
    }

    function categoryUrl(categoryId, categoryName) {
        const script = document.querySelector('script[src*="category-dropdown"]');
        const frontendRoot = script ? new URL("../", script.src) : new URL("./", window.location.href);
        const url = new URL("pages/search.html", frontendRoot);
        url.searchParams.set("category_id", String(categoryId));
        url.searchParams.set("category_name", categoryName);
        return url.href;
    }

    function validCategory(category) {
        return category && Number.isInteger(Number(category.category_id)) && String(category.name || "").trim();
    }

    function buildTree(categories) {
        const byId = new Map();
        categories.filter(validCategory).forEach(category => {
            const id = Number(category.category_id);
            byId.set(id, { ...category, category_id: id, children: [] });
        });
        const roots = [];
        byId.forEach(category => {
            const parentId = category.parent_category_id;
            const parent = parentId === null || parentId === undefined ? null : byId.get(Number(parentId));
            if (parent && parent.category_id !== category.category_id) parent.children.push(category);
            else if (parentId === null || parentId === undefined) roots.push(category);
        });
        return roots;
    }

    function makeNode(category, depth, ancestors = new Set(), rootId = category.category_id) {
        const item = document.createElement("li");
        item.className = "category-tree-item";
        item.setAttribute("role", "none");
        const row = document.createElement("div");
        row.className = "category-option-row";
        const link = document.createElement("a");
        link.className = "category-option";
        link.href = categoryUrl(category.category_id, category.name);
        link.setAttribute("role", "menuitem");
        link.style.setProperty("--category-depth", String(Math.min(depth, 3)));
        const icon = document.createElement("span");
        icon.className = "category-option-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.appendChild(makeCategoryIcon(rootId));
        const copy = document.createElement("span");
        copy.className = "category-option-copy";
        const label = document.createElement("strong");
        label.textContent = window.pmCategoryName?.(category) || category.name;
        copy.append(label);
        link.append(icon, copy);
        row.append(link);

        const safeAncestors = new Set(ancestors);
        if (!safeAncestors.has(category.category_id) && depth < 3 && category.children.length) {
            safeAncestors.add(category.category_id);
            const childList = document.createElement("ul");
            childList.className = "category-children";
            childList.setAttribute("role", "group");
            childList.hidden = true;
            childList.id = "category-children-" + category.category_id;
            category.children.forEach(child => childList.append(makeNode(child, depth + 1, safeAncestors, rootId)));
            const expand = document.createElement("button");
            expand.className = "category-expand";
            expand.type = "button";
            expand.setAttribute("aria-label", (window.pmT?.("Show ") || "Show ") + (window.pmCategoryName?.(category) || category.name) + (window.pmT?.(" subcategories") || " subcategories"));
            expand.setAttribute("aria-expanded", "false");
            expand.setAttribute("aria-controls", childList.id);
            expand.appendChild(makeExpandIcon());
            expand.addEventListener("click", () => {
                const expanded = expand.getAttribute("aria-expanded") === "true";
                expand.setAttribute("aria-expanded", String(!expanded));
                expand.setAttribute("aria-label", (window.pmT?.(expanded ? "Show " : "Hide ") || (expanded ? "Show " : "Hide ")) + (window.pmCategoryName?.(category) || category.name) + (window.pmT?.(" subcategories") || " subcategories"));
                childList.hidden = expanded;
            });
            row.append(expand);
            item.append(row, childList);
        } else {
            item.append(row);
        }
        return item;
    }

    let activeCategories = [];
    let activeFallback = false;
    function renderHomeCategories(categories) {
        const grid = document.getElementById("homeCategoryGrid");
        if (!grid) return;

        const roots = buildTree(categories);
        grid.replaceChildren();
        roots.forEach(category => {
            const card = document.createElement("a");
            card.className = "category-card";
            card.href = categoryUrl(category.category_id, category.name);
            card.setAttribute("aria-label", (window.pmT?.("Explore category") || "Explore category") + ": " + category.name);

            const icon = document.createElement("span");
            icon.className = "category-icon";
            icon.setAttribute("aria-hidden", "true");
            icon.appendChild(makeCategoryIcon(category.category_id));

            const title = document.createElement("h3");
            title.textContent = window.pmCategoryName?.(category) || category.name;

            const description = document.createElement("p");
            description.textContent = window.pmT?.("Explore category") || "Explore category";

            const arrow = document.createElement("span");
            arrow.className = "category-card-arrow";
            arrow.setAttribute("aria-hidden", "true");
            arrow.textContent = "↗";

            card.append(icon, title, description, arrow);
            grid.appendChild(card);
        });
    }

    function render(categories, isFallback) {
        activeCategories = categories;
        activeFallback = isFallback;
        const roots = buildTree(categories);
        const list = document.createElement("ul");
        list.className = "category-tree";
        list.setAttribute("role", "menu");
        roots.forEach(category => list.append(makeNode(category, 0)));
        options.replaceChildren(list);
        status.hidden = !isFallback;
        status.textContent = isFallback
            ? (window.pmT?.("Showing the verified 88-category hierarchy from the supplied database snapshot. The live category service is unavailable.") || "Showing the verified 88-category hierarchy from the supplied database snapshot. The live category service is unavailable.")
            : "";
        renderHomeCategories(categories);
    }

    async function loadCategories() {
        try {
            if (typeof PriceMatchAPI === "undefined" || typeof PriceMatchAPI.categories !== "function") {
                throw new Error("Category service is unavailable");
            }
            const categories = await PriceMatchAPI.categories();
            if (!Array.isArray(categories) || !categories.some(category => validCategory(category) && category.parent_category_id == null)) {
                throw new Error("Category service returned no root categories");
            }
            render(categories, false);
        } catch {
            render(fallbackCategories, true);
        }
    }

    document.addEventListener("pm:language-change", () => {
        panel.setAttribute("aria-label", window.pmT?.("Product categories") || "Product categories");
        backdrop.setAttribute("aria-label", window.pmT?.("Close category menu") || "Close category menu");
        if (activeCategories.length) render(activeCategories, activeFallback);
    });

    window.addEventListener("resize", () => {
        if (isOpen()) positionMobilePanel();
    });

    toggle.addEventListener("click", () => setOpen(!isOpen()));
    toggle.addEventListener("keydown", event => {
        if (event.key === "ArrowDown") {
            event.preventDefault();
            setOpen(true, "first");
        } else if (event.key === "ArrowUp") {
            event.preventDefault();
            setOpen(true, "last");
        } else if (event.key === "Escape" && isOpen()) {
            event.preventDefault();
            setOpen(false, "toggle");
        }
    });
    panel.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            event.preventDefault();
            setOpen(false, "toggle");
            return;
        }
        const items = focusableOptions();
        const index = items.indexOf(document.activeElement);
        if (index < 0 || !["ArrowDown", "ArrowUp"].includes(event.key)) return;
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        items[(index + step + items.length) % items.length]?.focus();
    });
    backdrop.addEventListener("click", () => setOpen(false));
    document.addEventListener("pointerdown", event => {
        if (isOpen() && !menu.contains(event.target)) setOpen(false);
    });
    menu.addEventListener("focusout", () => {
        window.setTimeout(() => {
            if (isOpen() && !menu.contains(document.activeElement)) setOpen(false);
        }, 0);
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && isOpen()) {
            event.preventDefault();
            setOpen(false, "toggle");
        }
    });

    loadCategories();
})();
