const loadingState = document.getElementById("loadingState");
const errorState = document.getElementById("errorState");
const errorMessage = document.getElementById("errorMessage");
const retryButton = document.getElementById("retryButton");
const productContent = document.getElementById("productContent");
const offerList = document.getElementById("offerList");
const offerSort = document.getElementById("offerSort");
const noOffersState = document.getElementById("noOffersState");
let loadedProduct = null;

function showError(message) {
    loadingState.hidden = true;
    productContent.hidden = true;
    errorState.hidden = false;
    if (errorMessage) errorMessage.textContent = message;
}

function displayOffers(product) {
    offerList.replaceChildren();
    const offers = [...(product.offers || [])];
    const prices = offers.map(offer => Number(offer.price)).filter(Number.isFinite);
    const lowest = prices.length ? Math.min(...prices) : null;
    offers.forEach(offer => {
        offer.is_lowest = lowest !== null && Number(offer.price) === lowest;
    });
    offers.sort((a, b) => {
        const aPrice = Number(a.price);
        const bPrice = Number(b.price);
        const aValid = Number.isFinite(aPrice);
        const bValid = Number.isFinite(bPrice);
        if (!aValid && !bValid) return 0;
        if (!aValid) return 1;
        if (!bValid) return -1;
        return offerSort.value === "high" ? bPrice - aPrice : aPrice - bPrice;
    });

    noOffersState.hidden = offers.length > 0;
    document.getElementById("offerCount").textContent = offers.length + " retailer offers found";
    offers.forEach(offer => offerList.appendChild(createOfferCard(offer)));
}

function renderProduct(product) {
    const productImage = document.getElementById("productImage");
    populateProductImage(productImage, product.image_url, product.category?.name, product.name);
    document.getElementById("productCategory").textContent = product.category?.name || "Product";
    document.getElementById("productName").textContent = product.name || "Unnamed product";
    document.getElementById("productBrand").textContent = product.brand?.name
        ? "Brand: " + product.brand.name : "Brand not specified";

    const attributes = document.getElementById("productAttributes");
    attributes.replaceChildren();
    [["Category", product.category?.name], ["Model", product.model], ["Variant", product.variant]]
        .filter(([, value]) => value)
        .forEach(([label, value]) => {
            const attribute = document.createElement("span");
            attribute.textContent = label + ": " + value;
            attributes.appendChild(attribute);
        });

    displayOffers(product);
    loadingState.hidden = true;
    errorState.hidden = true;
    productContent.hidden = false;
}

async function loadProduct() {
    loadingState.hidden = false;
    productContent.hidden = true;
    errorState.hidden = true;

    const productId = new URLSearchParams(window.location.search).get("id");
    if (!productId) {
        showError("No product was selected. Return to the products page and choose a product.");
        return;
    }

    try {
        const [product, offers] = await Promise.all([
            PriceMatchAPI.product(productId),
            PriceMatchAPI.offers(productId)
        ]);
        product.offers = offers;
        product.offer_count = offers.length;
        loadedProduct = product;
        renderProduct(product);
    } catch (error) {
        showError(error.message);
    }
}

offerSort?.addEventListener("change", () => {
    if (loadedProduct) displayOffers(loadedProduct);
});
retryButton?.addEventListener("click", loadProduct);
loadProduct();
