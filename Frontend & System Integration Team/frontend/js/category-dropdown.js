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
    panel.setAttribute("aria-label", "Product categories");
    const backdrop = document.createElement("button");
    backdrop.className = "category-backdrop";
    backdrop.type = "button";
    backdrop.tabIndex = -1;
    backdrop.setAttribute("aria-label", "Close category menu");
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
            expand.setAttribute("aria-label", "Show " + category.name + " subcategories");
            expand.setAttribute("aria-expanded", "false");
            expand.setAttribute("aria-controls", childList.id);
            expand.textContent = "⌄";
            expand.addEventListener("click", () => {
                const expanded = expand.getAttribute("aria-expanded") === "true";
                expand.setAttribute("aria-expanded", String(!expanded));
                expand.setAttribute("aria-label", (expanded ? "Show " : "Hide ") + category.name + " subcategories");
                childList.hidden = expanded;
            });
            row.append(expand);
            item.append(row, childList);
        } else {
            item.append(row);
        }
        return item;
    }

    function render(categories, isFallback) {
        const roots = buildTree(categories);
        const list = document.createElement("ul");
        list.className = "category-tree";
        list.setAttribute("role", "menu");
        roots.forEach(category => list.append(makeNode(category, 0)));
        options.replaceChildren(list);
        status.hidden = !isFallback;
        status.textContent = isFallback
            ? "Showing the 13 verified main categories. Subcategories will appear when the category service is available."
            : "";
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
            render(fallbackRoots.map(([category_id, name]) => ({
                category_id, name, parent_category_id: null
            })), true);
        }
    }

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
