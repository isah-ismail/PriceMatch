(() => {
    const menu = document.querySelector(".category-menu");
    const toggle = document.getElementById("categoryToggle");
    const panel = document.getElementById("categoryPanel");
    const options = panel?.querySelector(".category-options");

    if (!menu || !toggle || !panel) return;

    panel.style.maxHeight = "70vh";
    panel.style.overflowY = "auto";

    const backdrop = document.createElement("button");
    backdrop.className = "category-backdrop";
    backdrop.type = "button";
    backdrop.tabIndex = -1;
    backdrop.setAttribute("aria-label", "Close category menu");
    backdrop.hidden = true;
    document.body.insertBefore(backdrop, document.body.firstChild);

    const links = () => Array.from(panel.querySelectorAll("a[href]"));
    const isOpen = () => toggle.getAttribute("aria-expanded") === "true";

    function setOpen(open, focusTarget) {
        toggle.setAttribute("aria-expanded", String(open));
        panel.hidden = !open;
        backdrop.hidden = !open;
        if (open && focusTarget === "first") links()[0]?.focus();
        else if (open && focusTarget === "last") links().at(-1)?.focus();
        else if (!open && focusTarget === "toggle") toggle.focus();
    }

    function categoryLink(category, child = false) {
        const link = document.createElement("a");
        link.className = child ? "category-option category-option-child" : "category-option";
        if (child) link.style.paddingLeft = "30px";
        link.href = "search.html?category_id=" + encodeURIComponent(category.category_id) +
            "&category_name=" + encodeURIComponent(category.name);

        const icon = document.createElement("span");
        icon.className = "category-option-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = child ? "↳" : "🛍️";

        const copy = document.createElement("span");
        copy.className = "category-option-copy";
        const name = document.createElement("strong");
        name.textContent = category.name;
        const count = document.createElement("small");
        count.textContent = Number(category.product_count || 0).toLocaleString("tr-TR") + " products";
        copy.append(name, count);

        const arrow = document.createElement("span");
        arrow.className = "category-option-arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = "↗";
        link.append(icon, copy, arrow);
        return link;
    }

    async function loadCategories() {
        if (!options || typeof PriceMatchAPI === "undefined" || !PriceMatchAPI.categories) return;
        options.replaceChildren();
        try {
            const categories = await PriceMatchAPI.categories();
            const parents = categories.filter(category => category.parent_category_id === null || category.parent_category_id === undefined);
            if (!parents.length) throw new Error("No categories were returned.");

            const childrenByParent = new Map();
            categories.filter(category => category.parent_category_id !== null && category.parent_category_id !== undefined)
                .forEach(category => {
                    const parentId = String(category.parent_category_id);
                    if (!childrenByParent.has(parentId)) childrenByParent.set(parentId, []);
                    childrenByParent.get(parentId).push(category);
                });

            parents.forEach(parent => {
                options.appendChild(categoryLink(parent));
                (childrenByParent.get(String(parent.category_id)) || []).forEach(child => {
                    options.appendChild(categoryLink(child, true));
                });
            });
        } catch {
            const message = document.createElement("p");
            message.className = "category-load-error";
            message.setAttribute("role", "status");
            message.textContent = "Categories are temporarily unavailable.";
            options.replaceChildren(message);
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
        const menuLinks = links();
        const currentIndex = menuLinks.indexOf(document.activeElement);
        if (currentIndex === -1 || !["ArrowDown", "ArrowUp"].includes(event.key)) return;
        event.preventDefault();
        const direction = event.key === "ArrowDown" ? 1 : -1;
        menuLinks[(currentIndex + direction + menuLinks.length) % menuLinks.length].focus();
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
