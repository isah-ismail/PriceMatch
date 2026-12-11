(() => {
    const menu = document.querySelector(".category-menu");
    const toggle = document.getElementById("categoryToggle");
    const panel = document.getElementById("categoryPanel");
    const options = panel?.querySelector(".category-options");
    if (!menu || !toggle || !panel || !options) return;

    const fallbackRoots = [
        [101, "Groceries", "🥫"],
        [100, "Alcohol & Tobacco", "🍷"],
        [99, "Fashion", "👕"],
        [98, "Housing & Utilities", "🏠"],
        [97, "Home & Living", "🛋️"],
        [96, "Health", "🩺"],
        [95, "Vehicles & Transport", "🚗"],
        [94, "Electronics & Communication", "📱"],
        [93, "Sports, Recreation & Culture", "🎾"],
        [92, "Education", "📚"],
        [91, "Restaurants & Accommodation", "🍽️"],
        [90, "Insurance & Finance", "🛡️"],
        [89, "Personal Care & Other Services", "🧴"]
    ];
    // Exact 88-category snapshot supplied for deployment fallback; the API remains primary.
    const fallbackCategories = [{"category_id":101,"name":"Groceries","slug":"groceries","parent_category_id":null},{"category_id":137,"name":"Non-alcoholic Beverages","slug":"beverages","parent_category_id":101},{"category_id":138,"name":"Food","slug":"food","parent_category_id":101},{"category_id":100,"name":"Alcohol & Tobacco","slug":"alcohol-tobacco","parent_category_id":null},{"category_id":135,"name":"Tobacco","slug":"tobacco","parent_category_id":100},{"category_id":136,"name":"Alcoholic Beverages","slug":"alcohol","parent_category_id":100},{"category_id":99,"name":"Fashion","slug":"fashion","parent_category_id":null},{"category_id":133,"name":"Footwear","slug":"footwear","parent_category_id":99},{"category_id":160,"name":"Children's Footwear","slug":"childrens-footwear","parent_category_id":133},{"category_id":161,"name":"Women's Footwear","slug":"womens-footwear","parent_category_id":133},{"category_id":162,"name":"Men's Footwear","slug":"mens-footwear","parent_category_id":133},{"category_id":134,"name":"Clothing","slug":"clothing","parent_category_id":99},{"category_id":163,"name":"Dresses","slug":"dresses","parent_category_id":134},{"category_id":164,"name":"Women's Trousers","slug":"womens-trousers","parent_category_id":134},{"category_id":165,"name":"Men's Trousers","slug":"mens-trousers","parent_category_id":134},{"category_id":166,"name":"Women's Sweaters","slug":"womens-sweaters","parent_category_id":134},{"category_id":167,"name":"Men's Sweaters","slug":"mens-sweaters","parent_category_id":134},{"category_id":168,"name":"Women's Shirts","slug":"womens-shirts","parent_category_id":134},{"category_id":169,"name":"Men's Shirts","slug":"mens-shirts","parent_category_id":134},{"category_id":170,"name":"Women's T-Shirts","slug":"womens-tshirts","parent_category_id":134},{"category_id":171,"name":"Men's T-Shirts","slug":"mens-tshirts","parent_category_id":134},{"category_id":98,"name":"Housing & Utilities","slug":"housing","parent_category_id":null},{"category_id":131,"name":"Energy & Fuel","slug":"utilities","parent_category_id":98},{"category_id":132,"name":"Rent","slug":"rent","parent_category_id":98},{"category_id":97,"name":"Home & Living","slug":"home-living","parent_category_id":null},{"category_id":127,"name":"Household Maintenance","slug":"cleaning","parent_category_id":97},{"category_id":128,"name":"Home Appliances","slug":"appliances","parent_category_id":97},{"category_id":129,"name":"Home Textiles","slug":"home-textiles","parent_category_id":97},{"category_id":130,"name":"Furniture","slug":"furniture","parent_category_id":97},{"category_id":96,"name":"Health","slug":"health","parent_category_id":null},{"category_id":125,"name":"Outpatient Services","slug":"health-services","parent_category_id":96},{"category_id":126,"name":"Medicines & Health Products","slug":"health-products","parent_category_id":96},{"category_id":95,"name":"Vehicles & Transport","slug":"transport","parent_category_id":null},{"category_id":122,"name":"Bicycles","slug":"bicycles","parent_category_id":95},{"category_id":123,"name":"Motorcycles","slug":"motorcycles","parent_category_id":95},{"category_id":124,"name":"Cars","slug":"cars","parent_category_id":95},{"category_id":158,"name":"Used Cars","slug":"used-cars","parent_category_id":124},{"category_id":159,"name":"New Cars","slug":"new-cars","parent_category_id":124},{"category_id":174,"name":"Electric Cars","slug":"electric-cars","parent_category_id":159},{"category_id":175,"name":"Hybrid Cars","slug":"hybrid-cars","parent_category_id":159},{"category_id":176,"name":"Petrol Cars","slug":"petrol-cars","parent_category_id":159},{"category_id":94,"name":"Electronics & Communication","slug":"electronics","parent_category_id":null},{"category_id":116,"name":"Communication Services","slug":"communication-services","parent_category_id":94},{"category_id":117,"name":"Accessories","slug":"electronics-accessories","parent_category_id":94},{"category_id":118,"name":"Audio & Video","slug":"audio-video","parent_category_id":94},{"category_id":151,"name":"Audio-Video Equipment","slug":"audio-video-equipment","parent_category_id":118},{"category_id":152,"name":"Televisions","slug":"televisions","parent_category_id":118},{"category_id":119,"name":"Computer Peripherals","slug":"computer-peripherals","parent_category_id":94},{"category_id":120,"name":"Computers & Tablets","slug":"computers","parent_category_id":94},{"category_id":153,"name":"Tablets","slug":"tablets","parent_category_id":120},{"category_id":154,"name":"Desktops","slug":"desktops","parent_category_id":120},{"category_id":155,"name":"Laptops","slug":"laptops","parent_category_id":120},{"category_id":121,"name":"Mobile Phones","slug":"mobile-phones","parent_category_id":94},{"category_id":156,"name":"Feature Phones","slug":"feature-phones","parent_category_id":121},{"category_id":157,"name":"Smartphones","slug":"smartphones","parent_category_id":121},{"category_id":93,"name":"Sports, Recreation & Culture","slug":"recreation","parent_category_id":null},{"category_id":110,"name":"Package Holidays","slug":"holidays","parent_category_id":93},{"category_id":111,"name":"Books & Stationery","slug":"books-stationery","parent_category_id":93},{"category_id":112,"name":"Cultural Services","slug":"cultural-services","parent_category_id":93},{"category_id":113,"name":"Recreational Services","slug":"recreational-services","parent_category_id":93},{"category_id":114,"name":"Pets & Garden","slug":"pets-garden","parent_category_id":93},{"category_id":115,"name":"Recreational Goods","slug":"recreational-goods","parent_category_id":93},{"category_id":92,"name":"Education","slug":"education","parent_category_id":null},{"category_id":107,"name":"Higher Education","slug":"higher-education","parent_category_id":92},{"category_id":108,"name":"Secondary Education","slug":"secondary-education","parent_category_id":92},{"category_id":109,"name":"Primary & Early Education","slug":"primary-education","parent_category_id":92},{"category_id":91,"name":"Restaurants & Accommodation","slug":"restaurants-accommodation","parent_category_id":null},{"category_id":105,"name":"Accommodation","slug":"accommodation","parent_category_id":91},{"category_id":149,"name":"University Dormitories","slug":"dormitories","parent_category_id":105},{"category_id":172,"name":"Public Dormitories","slug":"public-dormitories","parent_category_id":149},{"category_id":173,"name":"Private Dormitories","slug":"private-dormitories","parent_category_id":149},{"category_id":150,"name":"Hotels","slug":"hotels","parent_category_id":105},{"category_id":106,"name":"Restaurants","slug":"restaurants","parent_category_id":91},{"category_id":90,"name":"Insurance & Finance","slug":"finance","parent_category_id":null},{"category_id":103,"name":"Banking Services","slug":"banking","parent_category_id":90},{"category_id":146,"name":"Money Transfer Fees","slug":"transfer-fees","parent_category_id":103},{"category_id":147,"name":"Other Banking Fees","slug":"banking-fees","parent_category_id":103},{"category_id":148,"name":"Credit Card Annual Fees","slug":"credit-card-fees","parent_category_id":103},{"category_id":104,"name":"Insurance","slug":"insurance","parent_category_id":90},{"category_id":89,"name":"Personal Care & Other Services","slug":"personal-care","parent_category_id":null},{"category_id":102,"name":"Beauty & Personal Care","slug":"beauty","parent_category_id":89},{"category_id":139,"name":"Personal Care Appliances","slug":"personal-care-appliances","parent_category_id":102},{"category_id":140,"name":"Oral Care","slug":"oral-care","parent_category_id":102},{"category_id":141,"name":"Sun Care","slug":"sun-care","parent_category_id":102},{"category_id":142,"name":"Hair Care","slug":"hair-care","parent_category_id":102},{"category_id":143,"name":"Deodorants","slug":"deodorants","parent_category_id":102},{"category_id":144,"name":"Perfumes","slug":"perfumes","parent_category_id":102},{"category_id":145,"name":"Cosmetics","slug":"cosmetics","parent_category_id":102}];
    const fallbackIcons = new Map(fallbackRoots.map(([id, , icon]) => [id, icon]));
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

    function setOpen(open, focusTarget) {
        toggle.setAttribute("aria-expanded", String(open));
        panel.hidden = !open;
        backdrop.hidden = !open;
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

    function makeNode(category, depth, ancestors = new Set()) {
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
        icon.textContent = fallbackIcons.get(category.category_id) || "•";
        const copy = document.createElement("span");
        copy.className = "category-option-copy";
        const label = document.createElement("strong");
        label.className = "api-source-text";
        label.textContent = category.name;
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
            category.children.forEach(child => childList.append(makeNode(child, depth + 1, safeAncestors)));
            const expand = document.createElement("button");
            expand.className = "category-expand";
            expand.type = "button";
            expand.setAttribute("aria-label", (window.pmT?.("Show ") || "Show ") + category.name + (window.pmT?.(" subcategories") || " subcategories"));
            expand.setAttribute("aria-expanded", "false");
            expand.setAttribute("aria-controls", childList.id);
            expand.textContent = "⌄";
            expand.addEventListener("click", () => {
                const expanded = expand.getAttribute("aria-expanded") === "true";
                expand.setAttribute("aria-expanded", String(!expanded));
                expand.setAttribute("aria-label", (window.pmT?.(expanded ? "Show " : "Hide ") || (expanded ? "Show " : "Hide ")) + category.name + (window.pmT?.(" subcategories") || " subcategories"));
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
            icon.textContent = fallbackIcons.get(category.category_id) || "•";

            const title = document.createElement("h3");
            title.className = "api-source-text";
            title.textContent = category.name;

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
