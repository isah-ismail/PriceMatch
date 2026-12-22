// This inbox reflects alert observations available on page load. Read state is device-local.
(() => {
    const bell = document.getElementById("bell");
    const tabs = [...document.querySelectorAll(".inbox-tabs button")];
    const all = document.getElementById("readAll");
    const list = document.getElementById("events");
    let index = 0, items = [], seen = new Set(), key, generation = 0, state = "";
    function mark(rows) {
        rows.forEach(row => seen.add(row.id));
        try { localStorage.setItem(key, JSON.stringify([...seen].slice(-500))); } catch {}
        render();
    }
    function render() {
        const unread = items.filter(row => !seen.has(row.id)).length;
        bell.querySelector("i").hidden = unread === 0;
        bell.setAttribute("aria-label", pmT("Notifications") + " (" + unread + ")");
        all.hidden = !unread;
        list.replaceChildren();
        if (!PriceMatchAPI.isAuthenticated()) {
            const login = document.createElement("button");
            login.className = "primary-link";
            login.textContent = pmT("Sign in");
            login.dataset.authAction = "login";
            login.onclick = () => document.addEventListener("pm:auth-close", () => {
                if (PriceMatchAPI.isAuthenticated()) queueMicrotask(() => document.getElementById("inbox").showModal());
            }, { once:true });
            list.append(login);
            return;
        }
        for (const item of items.filter(row => index === 0 || index === row.tab)) {
            const row = document.createElement("button");
            row.className = "event-row";
            row.classList.toggle("unread", !seen.has(item.id));
            row.innerHTML = '<div><strong></strong><p class="api-source-text"></p><small></small></div>';
            row.querySelector("strong").textContent = pmT(item.title);
            row.querySelector("p").textContent = item.name + " · " + pmFormatPrice(item.price,item.currency);
            if (item.date && Number.isFinite(Date.parse(item.date))) row.querySelector("small").textContent = new Date(item.date).toLocaleString(pmLanguage());
            if (item.image) {
                const photo = new Image(44,56);
                photo.src = item.image;
                photo.alt = "";
                photo.onerror = () => photo.remove();
                row.prepend(photo);
            }
            row.onclick = () => mark([item]);
            list.append(row);
        }
        if (!list.childElementCount) list.textContent = pmT(state || "No notifications yet");
    }
    async function refresh() {
        const version = ++generation;
        items = [];
        state = "Loading price alerts…";
        render();
        if (!PriceMatchAPI.isAuthenticated()) return;
        key = "fiyatto:seen:" + PriceMatchAPI.currentUser()?.id;
        try { seen = new Set(JSON.parse(localStorage.getItem(key) || "[]")); } catch { seen = new Set(); }
        try {
            const alerts = await PriceMatchAPI.alerts();
            if (generation !== version) return;
            state = "";
            items = alerts.flatMap(a => {
                const reached = a.triggered === true;
                const date = reached ? a.triggered_at || a.observed_at : a.created_at;
                if (!reached && !date) return [];
                const price = reached ? (a.observed_price ?? a.product?.lowest_price) : a.target_price;
                return [{id:[a.alert_id,reached,date,price].join("|"), tab:reached ? 1 : 2,
                    title:reached ? "Target price reached" : "Price alert created.",
                    date, price, currency:a.currency, name:a.product?.name || pmT("Product"), image:a.product?.image_url}];
            });
        } catch {
            if (generation !== version) return;
            state = "Price alerts couldn't be loaded";
        }
        render();
    }
    tabs.forEach((tab,i) => tab.onclick = () => {
        index = i;
        tabs.forEach(button => button.setAttribute("aria-pressed", String(button === tab)));
        render();
    });
    all.onclick = () => mark(items);
    document.addEventListener("pm:language-change", render);
    ["pm:auth-change","pm:alert-created","pm:alerts-updated"].forEach(name => document.addEventListener(name,refresh));
    refresh();
})();
