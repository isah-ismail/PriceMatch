// Shared site navigation and category taxonomy.
(() => {
    const categoryIconMarkup = {
        101: '<path d="M4 9h16l-1.2 11H5.2L4 9Z"/><path d="M3 9 7 4h10l4 5M9 13v3M15 13v3"/>',
        100: '<path d="M8 3h8l-1 7a3 3 0 0 1-6 0L8 3Z"/><path d="M12 13v7M8 21h8"/>',
        99: '<path d="m8 4 4 2 4-2 5 4-3 4-2-1v10H8V11l-2 1-3-4 5-4Z"/><path d="m8 4 4 4 4-4"/>',
        98: '<path d="m3 11 9-8 9 8"/><path d="M5 10v10h14V10M9 20v-6h6v6"/>',
        97: '<path d="M4 11V8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v8H4v-5Z"/><path d="M4 12H2v5h20v-5h-2M6 17v3M18 17v3"/>',
        96: '<path d="M20.5 8.5c0 5.2-8.5 11-8.5 11s-8.5-5.8-8.5-11A4.5 4.5 0 0 1 12 6.3a4.5 4.5 0 0 1 8.5 2.2Z"/><path d="M3 12h4l2-3 3 6 2-3h7"/>',
        95: '<path d="M3 16H2v-4l4-1 3-5h6l4 5 3 1v4h-2M8 16h8M6 11h13M12 6v5"/><circle cx="6" cy="16" r="2.2"/><circle cx="18" cy="16" r="2.2"/>',
        94: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M10 5h4M11 18.5h2"/>',
        93: '<path d="M8 4h8l-1 6a3 3 0 0 1-6 0L8 4Z"/><path d="M8 6H5a3 3 0 0 0 3 5M16 6h3a3 3 0 0 1-3 5M12 13v5M8 21h8M9 18h6"/>',
        92: '<path d="M3 5.5A2.5 2.5 0 0 1 5.5 3H11v17H5.5A2.5 2.5 0 0 0 3 22V5.5ZM21 5.5A2.5 2.5 0 0 0 18.5 3H13v17h5.5A2.5 2.5 0 0 1 21 22V5.5Z"/>',
        91: '<path d="M4 3v6a3 3 0 0 0 6 0V3M7 3v18M17 3v18M17 3c-2 2-3 4-3 7h3"/>',
        90: '<path d="M12 2 20 5v6c0 5-3.5 8.5-8 11-4.5-2.5-8-6-8-11V5l8-3Z"/><path d="m8.5 12 2.2 2.2 4.8-5"/>',
        89: '<path d="M8 2h8l3 2m-7-2v4M9 9V6h6v3M8 9h8a2 2 0 0 1 2 2v10H6V11a2 2 0 0 1 2-2ZM6 13h12M6 17h12"/>'
    };
    const paths = {
        menu: "M3 6h18M3 12h18M3 18h18", close: "M5 5l14 14M5 19 19 5",
        bell: "M3 18h18c-4-4 1-14-9-14S7 14 3 18ZM10 21q2 2 4 0M12 2v2",
        search: "M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0Zm-2 6 6 6",
        user: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 8 0 0 1 16 0",
        tag: "M3 3h9l10 10-9 9L3 12ZM8 8h.1", next: "M9 5l7 7-7 7",
        prev: "M15 5l-7 7 7 7", down: "M6 9l6 6 6-6",
        globe: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z",
        info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v6M12 7h.1",
        grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
        filter: "M2 7h5m4 0h11M2 17h12m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M14 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
        sort: "M7 21V3L3 7m4-4 4 4m6-4v18l-4-4m4 4 4-4"
    };
    window.pmIcon = key => '<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.75">' +
        (key === "heart" ? '<use href="' + base + 'assets/heart.svg#heart"/>' : categoryIconMarkup[key] || '<path d="' + (paths[key] || paths.grid) + '"/>') + '</svg>';
    const fallbackCategories = [{"category_id":101,"name":"Groceries","slug":"groceries","parent_category_id":null},{"category_id":137,"name":"Non-alcoholic Beverages","slug":"beverages","parent_category_id":101},{"category_id":138,"name":"Food","slug":"food","parent_category_id":101},{"category_id":100,"name":"Alcohol & Tobacco","slug":"alcohol-tobacco","parent_category_id":null},{"category_id":135,"name":"Tobacco","slug":"tobacco","parent_category_id":100},{"category_id":136,"name":"Alcoholic Beverages","slug":"alcohol","parent_category_id":100},{"category_id":99,"name":"Fashion","slug":"fashion","parent_category_id":null},{"category_id":133,"name":"Footwear","slug":"footwear","parent_category_id":99},{"category_id":160,"name":"Children's Footwear","slug":"childrens-footwear","parent_category_id":133},{"category_id":161,"name":"Women's Footwear","slug":"womens-footwear","parent_category_id":133},{"category_id":162,"name":"Men's Footwear","slug":"mens-footwear","parent_category_id":133},{"category_id":134,"name":"Clothing","slug":"clothing","parent_category_id":99},{"category_id":163,"name":"Dresses","slug":"dresses","parent_category_id":134},{"category_id":164,"name":"Women's Trousers","slug":"womens-trousers","parent_category_id":134},{"category_id":165,"name":"Men's Trousers","slug":"mens-trousers","parent_category_id":134},{"category_id":166,"name":"Women's Sweaters","slug":"womens-sweaters","parent_category_id":134},{"category_id":167,"name":"Men's Sweaters","slug":"mens-sweaters","parent_category_id":134},{"category_id":168,"name":"Women's Shirts","slug":"womens-shirts","parent_category_id":134},{"category_id":169,"name":"Men's Shirts","slug":"mens-shirts","parent_category_id":134},{"category_id":170,"name":"Women's T-Shirts","slug":"womens-tshirts","parent_category_id":134},{"category_id":171,"name":"Men's T-Shirts","slug":"mens-tshirts","parent_category_id":134},{"category_id":98,"name":"Housing & Utilities","slug":"housing","parent_category_id":null},{"category_id":131,"name":"Energy & Fuel","slug":"utilities","parent_category_id":98},{"category_id":132,"name":"Rent","slug":"rent","parent_category_id":98},{"category_id":97,"name":"Home & Living","slug":"home-living","parent_category_id":null},{"category_id":127,"name":"Household Maintenance","slug":"cleaning","parent_category_id":97},{"category_id":128,"name":"Home Appliances","slug":"appliances","parent_category_id":97},{"category_id":129,"name":"Home Textiles","slug":"home-textiles","parent_category_id":97},{"category_id":130,"name":"Furniture","slug":"furniture","parent_category_id":97},{"category_id":96,"name":"Health","slug":"health","parent_category_id":null},{"category_id":125,"name":"Outpatient Services","slug":"health-services","parent_category_id":96},{"category_id":126,"name":"Medicines & Health Products","slug":"health-products","parent_category_id":96},{"category_id":95,"name":"Vehicles & Transport","slug":"transport","parent_category_id":null},{"category_id":122,"name":"Bicycles","slug":"bicycles","parent_category_id":95},{"category_id":123,"name":"Motorcycles","slug":"motorcycles","parent_category_id":95},{"category_id":124,"name":"Cars","slug":"cars","parent_category_id":95},{"category_id":158,"name":"Used Cars","slug":"used-cars","parent_category_id":124},{"category_id":159,"name":"New Cars","slug":"new-cars","parent_category_id":124},{"category_id":174,"name":"Electric Cars","slug":"electric-cars","parent_category_id":159},{"category_id":175,"name":"Hybrid Cars","slug":"hybrid-cars","parent_category_id":159},{"category_id":176,"name":"Petrol Cars","slug":"petrol-cars","parent_category_id":159},{"category_id":94,"name":"Electronics & Communication","slug":"electronics","parent_category_id":null},{"category_id":116,"name":"Communication Services","slug":"communication-services","parent_category_id":94},{"category_id":117,"name":"Accessories","slug":"electronics-accessories","parent_category_id":94},{"category_id":118,"name":"Audio & Video","slug":"audio-video","parent_category_id":94},{"category_id":151,"name":"Audio-Video Equipment","slug":"audio-video-equipment","parent_category_id":118},{"category_id":152,"name":"Televisions","slug":"televisions","parent_category_id":118},{"category_id":119,"name":"Computer Peripherals","slug":"computer-peripherals","parent_category_id":94},{"category_id":120,"name":"Computers & Tablets","slug":"computers","parent_category_id":94},{"category_id":153,"name":"Tablets","slug":"tablets","parent_category_id":120},{"category_id":154,"name":"Desktops","slug":"desktops","parent_category_id":120},{"category_id":155,"name":"Laptops","slug":"laptops","parent_category_id":120},{"category_id":121,"name":"Mobile Phones","slug":"mobile-phones","parent_category_id":94},{"category_id":156,"name":"Feature Phones","slug":"feature-phones","parent_category_id":121},{"category_id":157,"name":"Smartphones","slug":"smartphones","parent_category_id":121},{"category_id":93,"name":"Sports, Recreation & Culture","slug":"recreation","parent_category_id":null},{"category_id":110,"name":"Package Holidays","slug":"holidays","parent_category_id":93},{"category_id":111,"name":"Books & Stationery","slug":"books-stationery","parent_category_id":93},{"category_id":112,"name":"Cultural Services","slug":"cultural-services","parent_category_id":93},{"category_id":113,"name":"Recreational Services","slug":"recreational-services","parent_category_id":93},{"category_id":114,"name":"Pets & Garden","slug":"pets-garden","parent_category_id":93},{"category_id":115,"name":"Recreational Goods","slug":"recreational-goods","parent_category_id":93},{"category_id":92,"name":"Education","slug":"education","parent_category_id":null},{"category_id":107,"name":"Higher Education","slug":"higher-education","parent_category_id":92},{"category_id":108,"name":"Secondary Education","slug":"secondary-education","parent_category_id":92},{"category_id":109,"name":"Primary & Early Education","slug":"primary-education","parent_category_id":92},{"category_id":91,"name":"Restaurants & Accommodation","slug":"restaurants-accommodation","parent_category_id":null},{"category_id":105,"name":"Accommodation","slug":"accommodation","parent_category_id":91},{"category_id":149,"name":"University Dormitories","slug":"dormitories","parent_category_id":105},{"category_id":172,"name":"Public Dormitories","slug":"public-dormitories","parent_category_id":149},{"category_id":173,"name":"Private Dormitories","slug":"private-dormitories","parent_category_id":149},{"category_id":150,"name":"Hotels","slug":"hotels","parent_category_id":105},{"category_id":106,"name":"Restaurants","slug":"restaurants","parent_category_id":91},{"category_id":90,"name":"Insurance & Finance","slug":"finance","parent_category_id":null},{"category_id":103,"name":"Banking Services","slug":"banking","parent_category_id":90},{"category_id":146,"name":"Money Transfer Fees","slug":"transfer-fees","parent_category_id":103},{"category_id":147,"name":"Other Banking Fees","slug":"banking-fees","parent_category_id":103},{"category_id":148,"name":"Credit Card Annual Fees","slug":"credit-card-fees","parent_category_id":103},{"category_id":104,"name":"Insurance","slug":"insurance","parent_category_id":90},{"category_id":89,"name":"Personal Care & Other Services","slug":"personal-care","parent_category_id":null},{"category_id":102,"name":"Beauty & Personal Care","slug":"beauty","parent_category_id":89},{"category_id":139,"name":"Personal Care Appliances","slug":"personal-care-appliances","parent_category_id":102},{"category_id":140,"name":"Oral Care","slug":"oral-care","parent_category_id":102},{"category_id":141,"name":"Sun Care","slug":"sun-care","parent_category_id":102},{"category_id":142,"name":"Hair Care","slug":"hair-care","parent_category_id":102},{"category_id":143,"name":"Deodorants","slug":"deodorants","parent_category_id":102},{"category_id":144,"name":"Perfumes","slug":"perfumes","parent_category_id":102},{"category_id":145,"name":"Cosmetics","slug":"cosmetics","parent_category_id":102}];
    const el = id => document.getElementById(id);
    const pages = location.pathname.includes("/pages/") ? "" : "pages/";
    const base = pages ? "" : "../";
    const home = base + "index.html";
    const logo = '<a class="wordmark" href="' + home + '" aria-label="Fiyatto"><img src="' + base + 'assets/fiyatto.svg" alt="Fiyatto"></a>';
    const close = '<button class="round" data-close aria-label="Close dialog">' + pmIcon("close") + '</button>';
    const language = '<label class="nav-line">' + pmIcon("globe") + '<span>Language</span><select class="site-language" aria-label="Language"><option value="tr">TR</option><option value="en">EN</option><option value="ar">AR</option></select></label>';
    document.body.insertAdjacentHTML("afterbegin", `
        <header class="shop-header">
            <div class="announcement" tabindex="0"><span id="message"></span></div>
            <div class="top-row">
                <button class="round" id="menuButton" aria-label="Menu" aria-haspopup="dialog">${pmIcon("menu")}</button>
                ${logo}
                <form id="searchForm" action="${pages}search.html" role="search">
                    <button type="submit" aria-label="Search">${pmIcon("search")}</button>
                    <input type="search" name="q" id="searchInput" placeholder="Search for products, brands or stores" aria-label="Search products">
                </form>
                <a class="round" href="${pages}favorites.html" aria-label="Favorites">${pmIcon("heart")}</a>
                <button id="bell" class="round" aria-haspopup="dialog" aria-label="Notifications">${pmIcon("bell")}<i hidden></i></button>
            </div>
        </header>
        <dialog id="drawer" class="sheet side" aria-label="Menu">
            <div class="sheet-head">${logo}<button type="button" class="round" data-close autofocus aria-label="Close dialog">${pmIcon("close")}</button></div>
            <div id="profile"></div>
            <nav>
                <a class="nav-line" href="${home}">${pmIcon(98)} Home</a>
                <a class="nav-line" href="${pages}alerts.html">${pmIcon("tag")} Price alerts</a>
                <button class="nav-line" id="categoryToggle" aria-controls="categoryTree" aria-expanded="false">${pmIcon("grid")} Categories ${pmIcon("down")}</button>
                <div id="categoryTree" hidden></div>
            </nav>
            ${language}
            <a class="nav-line" href="${home}#aboutPriceMatch">${pmIcon("info")} About Fiyatto</a>
            <button class="nav-line" data-auth-action="logout" hidden>Log out</button>
        </dialog>
        <dialog id="inbox" class="sheet" aria-labelledby="inboxTitle">
            <div class="sheet-head"><h2 id="inboxTitle">Notifications</h2>${close}</div>
            <div class="inbox-tabs"><button aria-pressed="true">All</button><button aria-pressed="false">Price drops</button><button aria-pressed="false">Updates</button></div>
            <button id="readAll">Mark all as read</button><div id="events" aria-live="polite"></div>
        </dialog>`);
    document.querySelector("main").insertAdjacentHTML("afterend", `
        <footer class="shop-footer">
            <div class="footer-links">
                <div>${logo}<p>Compare with clarity. Choose with confidence.</p><a class="catalog-link" href="${pages}search.html">Browse all products</a></div>
                <div><h3>Explore</h3><a href="${pages}search.html">All products</a><a href="${home}#homeWinterSection">Winter collection</a><a href="${home}#homeRetailersTitle">Our retailers</a><a href="${home}#aboutPriceMatch">About Fiyatto</a></div>
                <div><h3>Popular categories</h3><nav id="footerCategories"></nav></div>
                <div><h3>Shop by retailer</h3><nav id="footerStores"></nav><a class="all-retailers" href="${pages}retailers.html">View all retailers</a></div>
            </div>
            <div class="legal"><span>© 2026 Fiyatto. All rights reserved.</span><span>Prices are latest recorded observations, not live quotes.</span><button id="cookieSettingsLink">Cookie settings</button></div>
        </footer>`);
    const input = el("searchInput");
    input.value = new URLSearchParams(location.search).get("q") || "";
    el("searchForm").onsubmit = () => { input.value = input.value.trim(); input.disabled = !input.value; };
    window.addEventListener("pageshow", () => input.disabled = false);
    const alertButton = el("priceAlertButton");
    if (alertButton) alertButton.innerHTML = pmIcon("bell") + " Set price alert";
    el("policySettings")?.addEventListener("click", () => el("cookieSettingsLink").click());
    el("menuButton").onclick = () => {
        el("drawer").showModal();
        el("drawer").scrollTop = 0;
    };
    el("allCategories")?.addEventListener("click", () => {
        const toggle = el("categoryToggle");
        const tree = el("categoryTree");
        tree.querySelectorAll('button[aria-expanded="true"]').forEach(button => button.click());
        if (tree.hidden) toggle.click();
        el("drawer").showModal();
        toggle.focus({ preventScroll:true });
        toggle.scrollIntoView({ block:"start" });
    });
    el("bell").onclick = () => el("inbox").showModal();
    document.addEventListener("click", e => {
        const sheet = e.target.closest("dialog.sheet");
        if (!sheet) return;
        const bounds = sheet.getBoundingClientRect();
        if (e.target.closest("[data-close],a,[data-auth-action]") || e.target === sheet &&
            (e.clientX < bounds.left || e.clientX > bounds.right || e.clientY < bounds.top || e.clientY > bounds.bottom)) sheet.close();
    });
    function disclose(button, group) {
        button.onclick = () => {
            group.hidden = !group.hidden;
            button.setAttribute("aria-expanded", String(!group.hidden));
        };
    }
    disclose(el("categoryToggle"), el("categoryTree"));
    function makeLink(text, params) {
        const a = document.createElement("a");
        a.href = pages + "search.html?" + new URLSearchParams(params);
        a.textContent = text;
        a.className = "api-source-text";
        return a;
    }
    let categories = fallbackCategories;
    const categoryIds = new Map(fallbackCategories.map(c => [c.name.toLowerCase(),c.category_id]));
    const translateCategory = window.pmCategoryName;
    window.pmCategoryName = category => translateCategory(category?.category_id || !category?.name ? category :
        {...category, category_id:category.id ?? categoryIds.get(category.name.toLowerCase())});
    function drawTree() {
        const tree = el("categoryTree"), footer = el("footerCategories");
        tree.replaceChildren();
        footer.replaceChildren();
        function branch(parent, container, depth) {
            const rows = categories.filter(c => (c.parent_category_id ?? null) === parent)
                .sort((a,b) => pmCategoryName(a).localeCompare(pmCategoryName(b), pmLanguage()));
            for (const c of rows) {
                const name = pmCategoryName(c), row = document.createElement("div");
                const link = makeLink(name, {category_id:c.category_id,category_name:name});
                row.className = "cat-row";
                if (!depth) {
                    footer.append(link.cloneNode(true));
                    link.insertAdjacentHTML("afterbegin", '<i>' + pmIcon(c.category_id) + '</i>');
                }
                row.append(link);
                container.append(row);
                if (!categories.some(item => item.parent_category_id === c.category_id)) continue;
                const children = document.createElement("div"), button = document.createElement("button");
                children.hidden = true;
                children.className = "subtree";
                children.id = "children-" + c.category_id;
                button.innerHTML = pmIcon("down");
                button.setAttribute("aria-label", name);
                button.setAttribute("aria-controls", children.id);
                button.setAttribute("aria-expanded", "false");
                row.append(button);
                container.append(children);
                disclose(button, children);
                branch(c.category_id, children, depth + 1);
            }
        }
        branch(null, tree, 0);
    }
    drawTree();
    window.pmCategories = PriceMatchAPI.categories().then(items => items.length ? items : fallbackCategories).catch(() => fallbackCategories);
    window.pmCategories.then(items => { categories = items; drawTree(); });
    // Prefer the featured stores in the design when present in this catalogue.
    const featured = ["A101", "Avansas", "Bauhaus", "Beymen", "Decathlon", "Gratis",
        "IKEA", "Koçtaş", "LC Waikiki", "MediaMarkt", "Migros", "Teknosa"];
    const storeKey = name => name.toUpperCase().replace(/İ/g, "I").replace(/\s+/g, "");
    const collator = new Intl.Collator("tr", { sensitivity:"base", numeric:true });
    function storeLink(store) {
        const link = makeLink(store.name, {retailer_id:store.id, retailer_name:store.name});
        link.dir = "auto";
        return link;
    }
    function drawDirectory(directory, stores) {
        const groups = new Map();
        for (const store of stores) {
            const initial = store.name[0].toLocaleUpperCase("tr");
            const letter = /\p{L}/u.test(initial) ? initial : "#";
            if (!groups.has(letter)) {
                const group = document.createElement("section");
                const title = document.createElement("h2");
                title.textContent = letter;
                group.append(title);
                groups.set(letter, group);
            }
            groups.get(letter).append(storeLink(store));
        }
        directory.replaceChildren(...groups.values());
    }
    let storesFailed = false;
    function showStoreStatus() {
        const status = el("directoryStatus");
        const message = pmT(storesFailed ? "Retailers are currently unavailable." : "Loading retailers…");
        if (status && !status.hidden) status.textContent = message;
        if (storesFailed) el("footerStores").textContent = message;
    }
    async function loadStores() {
        const directory = el("retailerDirectory"), status = el("directoryStatus");
        const footer = el("footerStores");
        storesFailed = false;
        if (directory) el("retryRetailers").hidden = true;
        showStoreStatus();
        try {
            const stores = (await PriceMatchAPI.retailers()).map(item => ({
                id:item.retailer_id ?? item.id ?? item.key,
                name:String(item.name || item.retailer_name || "").trim()
            })).filter(store => store.name && store.id != null && store.id !== "")
                .sort((a,b) => collator.compare(a.name,b.name));
            if (!stores.length) throw new Error("Empty catalogue");
            const byName = new Map(stores.map(store => [storeKey(store.name), store]));
            const picks = featured.map(name => byName.get(storeKey(name))).filter(Boolean);
            const shortlist = [...new Set([...picks, ...stores])].slice(0,12);
            footer.replaceChildren(...shortlist.map(storeLink));
            if (directory) {
                drawDirectory(directory, stores);
                status.hidden = true;
            }
        } catch {
            storesFailed = true;
            showStoreStatus();
            if (directory) el("retryRetailers").hidden = false;
        }
    }
    el("retryRetailers")?.addEventListener("click", loadStores);
    if (el("retailerDirectory") || el("homeRetailerViewport") || !("IntersectionObserver" in window)) {
        loadStores();
    } else {
        const observer = new IntersectionObserver(([entry]) => {
            if (!entry.isIntersecting) return;
            observer.disconnect();
            loadStores();
        }, { rootMargin: "300px 0px" });
        observer.observe(el("footerStores"));
    }

    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    // Only track real mouse hover. Touch browsers may retain :hover after a tap.
    window.pmCanAnimate = region => {
        let hovering = false, touching = false;
        region.addEventListener("pointerenter", event => { hovering = event.pointerType === "mouse"; });
        region.addEventListener("pointerleave", () => { hovering = false; });
        const onTouch = event => { touching = event.touches.length > 0; };
        for (const event of ["touchstart", "touchend", "touchcancel"]) {
            region.addEventListener(event, onTouch, {passive:true});
        }
        return () => !reduced.matches && !document.hidden && !hovering && !touching &&
            !region.matches(":focus-visible") && !region.querySelector(":focus-visible");
    };
    const canRotate = pmCanAnimate(el("message").parentElement);
    const messages = ["Smarter shopping starts here.", "Compare stores. Choose with confidence."];
    let messageIndex = 0;
    function banner() {
        if (reduced.matches) {
            messageIndex = 0;
            el("message").getAnimations?.().forEach(animation => animation.cancel());
        }
        el("message").textContent = pmT(messages[messageIndex]);
    }
    reduced.addEventListener("change", banner);
    setInterval(() => {
        if (!canRotate()) return;
        messageIndex = 1 - messageIndex;
        banner();
        el("message").animate?.([{opacity:0},{opacity:1}],400);
    }, 5000);
    function account() {
        const user = PriceMatchAPI.currentUser();
        const label = user?.name || user?.email || pmT("Welcome!");
        el("profile").innerHTML = pmIcon("user") + '<div><strong class="api-source-text"></strong>' +
            (user ? '<a href="' + pages + 'account.html">' + pmT("View my account") + '</a>' :
                '<button data-auth-action="login">' + pmT("Sign in") + '</button> / <button data-auth-action="register">' + pmT("Register") + '</button>') + '</div>' + pmIcon("next");
        el("profile").querySelector("strong").textContent = label;
        el("profile").onclick = e => {
            if (!e.target.closest("button,a")) el("profile").querySelector("a,button").click();
        };
        document.querySelectorAll('[data-auth-action="logout"]').forEach(b => b.hidden = !user);
        if (el("accountSettings")) {
            el("accountName").textContent = label;
            el("accountSignIn").hidden = !!user;
            el("accountLanguage").innerHTML = language;
        }
        document.querySelectorAll(".site-language").forEach(select => {
            select.value = pmLanguage();
            select.onchange = () => pmSetLanguage(select.value);
            select.previousElementSibling.textContent = pmT("Language");
        });
    }
    document.addEventListener("pm:language-change", () => { account(); drawTree(); banner(); showStoreStatus(); });
    document.addEventListener("pm:auth-change", account);
    document.addEventListener("pm:session", account);
    account();
    banner();
})();
