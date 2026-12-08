(() => {
    const menu = document.querySelector(".category-menu");
    const toggle = document.getElementById("categoryToggle");
    const panel = document.getElementById("categoryPanel");
    const options = panel?.querySelector(".category-options");
    if (!menu || !toggle || !panel || !options) return;

    panel.style.maxHeight = "70vh";
    panel.style.overflowY = "auto";

    const catalog = [
        ["Food", "🥫"], ["Alcohol & Tobacco", "🍷"], ["Clothing", "👕"],
        ["Housing", "🏠"], ["Furnishings", "🛋️"], ["Health", "🩺"],
        ["Transport", "🚗"], ["Communication", "📱"], ["Recreation", "🎾"],
        ["Education", "📚"], ["Restaurants", "🍽️"], ["Insurance", "🛡️"],
        ["Personal Care", "🧴"]
    ];

    const status = document.createElement("p");
    status.className = "category-load-error";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    status.hidden = true;
    options.after(status);

    const backdrop = document.createElement("button");
    backdrop.className = "category-backdrop";
    backdrop.type = "button";
    backdrop.tabIndex = -1;
    backdrop.setAttribute("aria-label", "Close category menu");
    backdrop.hidden = true;
    document.body.insertBefore(backdrop, document.body.firstChild);

    const focusableOptions = () => Array.from(panel.querySelectorAll(".category-option"));
    const isOpen = () => toggle.getAttribute("aria-expanded") === "true";

    function setOpen(open, focusTarget) {
        toggle.setAttribute("aria-expanded", String(open));
        panel.hidden = !open;
        backdrop.hidden = !open;
        if (open && focusTarget === "first") focusableOptions()[0]?.focus();
        else if (open && focusTarget === "last") focusableOptions().at(-1)?.focus();
        else if (!open && focusTarget === "toggle") toggle.focus();
    }

    function normalizedName(value) {
        return String(value || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
            .toLocaleLowerCase("en").replace(/[^a-z0-9]+/g, " ").trim();
    }

    function makeOption(name, iconName, apiCategory) {
        const option = document.createElement(apiCategory ? "a" : "button");
        option.className = "category-option";
        if (apiCategory) {
            // Use only IDs returned by GET /api/v1/categories.
            option.href = "search.html?category_id=" + encodeURIComponent(apiCategory.category_id) +
                "&category_name=" + encodeURIComponent(name);
        } else {
            option.type = "button";
            option.setAttribute("aria-describedby", "categoryStatus");
            option.addEventListener("click", () => {
                status.id = "categoryStatus";
                status.textContent = name + " is listed, but filtering will work after its API category is mapped.";
                status.hidden = false;
            });
        }

        const icon = document.createElement("span");
        icon.className = "category-option-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = iconName;
        const copy = document.createElement("span");
        copy.className = "category-option-copy";
        const label = document.createElement("strong");
        label.textContent = name;
        const detail = document.createElement("small");
        detail.textContent = apiCategory ? "Browse products" : "Filtering not connected yet";
        copy.append(label, detail);
        const arrow = document.createElement("span");
        arrow.className = "category-option-arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = apiCategory ? "↗" : "·";
        option.append(icon, copy, arrow);
        return option;
    }

    async function loadCategories() {
        let apiCategories = [];
        if (typeof PriceMatchAPI !== "undefined" && PriceMatchAPI.categories) {
            try {
                apiCategories = await PriceMatchAPI.categories();
            } catch {
                // The static catalog remains usable when the API is not configured or reachable.
            }
        }
        const parents = apiCategories.filter(category =>
            category.parent_category_id === null || category.parent_category_id === undefined
        );
        const byName = new Map(parents.map(category => [normalizedName(category.name), category]));
        options.replaceChildren(...catalog.map(([name, iconName]) =>
            makeOption(name, iconName, byName.get(normalizedName(name)))
        ));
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
        const optionsInMenu = focusableOptions();
        const index = optionsInMenu.indexOf(document.activeElement);
        if (index < 0 || !["ArrowDown", "ArrowUp"].includes(event.key)) return;
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        optionsInMenu[(index + step + optionsInMenu.length) % optionsInMenu.length].focus();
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
