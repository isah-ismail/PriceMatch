"""Public category feeds used by the study. Keep the main image per product, without prices."""
import gzip
import html
import json
import logging
import math
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import common
from product_images import image_url

STORES = (
    "Ikea", "MadameCoco", "ToyzzShop", "HanCivata", "Tchibo", "Vestel", "Korayspor", "Sportive",
    "BeymenBeauty", "Bauhaus", "Vivense", "Afeks", "Yapimaks", "EnglishHome", "ZuhalMuzik",
    "LCWHome", "Chakra", "TasciYapi", "Ereyon", "Baymedikal",
)
SPORT_CATEGORIES = (
    "sporlar-fitness-kiyafetleri sporlar-kosu-kiyafetleri sporlar-trail-kiyafetleri sporlar-tenis-kiyafetleri "
    "erkek-tayt kadin-tayt cocuk-tayt kadin-sporcu-sutyeni erkek-mayo kadin-mayo cocuk-mayo erkek-forma "
    "kadin-forma takim-sporlari-forma takim-sporlari-kaleci-formasi takim-sporlari-antrenman-tayti "
    "sporlar-fitness-aletleri sporlar-fitness-aksesuarlari sporlar-fitness-eldiveni sporlar-outdoor-ekipmanlari "
    "sporlar-kamp-sandalyesi-ve-masasi sporlar-masa-tenisi-raketi sporlar-masa-tenisi-topu sporlar-paten-kaykay "
    "sporlar-scooter sporlar-boks sporlar-hentbol sporlar-voleybol sporlar-snorkel sporlar-diger-ekipmanlar"
).split()
BAUHAUS_CATEGORIES = (
    "isitma-ve-sogutma", "bahce", "hirdavat", "makine-ve-el-aletleri", "mobilya", "banyo",
    "aydinlatma-ve-elektro", "mutfak", "dekorasyon-ve-ev-gerecleri", "parke-ve-kapilar",
    "boya-ve-insaat", "guvenlik-ekipmanlari", "oto", "yilbasi",
)
VIVENSE_CATEGORIES = (
    "oturma-odasi-mobilyalari", "yatak-odasi", "yemek-odasi-mutfak", "bebek-cocuk-ve-genc-odalari",
    "calisma-odasi", "bahce-mobilyalari", "aydinlatma-modelleri", "hali-modelleri",
    "ev-tekstili", "ev-dekorasyonu", "banyo", "antre-dekorasyonu", "sofra",
    "uyku-grubu-1764057275", "yapi-market", "home-cosmetics", "evcil-hayvan-urunleri",
    "ev-bitkileri", "ev-gerecleri",
)
AFEKS_CATEGORIES = (
    "/Beyaz-Esya", "/Mutfak", "/Banyo", "/Mobilya", "/Bahce", "/Hirdavat", "/Boya",
    "/Elektrikli-El-Aleti", "/Aydinlatma-ve-Elektrik", "/Dekorasyon-ve-Ev-Gereci",
    "/Isitma-ve-Sogutma", "/Seramik-ve-Insaat", "/Super-Market", "/Oto",
    "/Spor-ve-Outdoor", "/Parke-ve-Ahsap", "/Evcil-Hayvan", "/Kirtasiye",
)
ENGLISHHOME_CATEGORIES = (
    "c-yatak-odasi", "c-sofra", "c-mutfak", "c-kucuk-ev-aletleri", "c-dekorasyon",
    "c-banyo", "c-kisisel-bakim-kozmetik", "c-hali-kilim", "c-ceyiz-listesi", "yeni-ev-hediyesi",
)
ENGLISHHOME_BASE_FILTER = {
    "CategoryIdList": [], "BrandIdList": [], "SupplierIdList": [],
    "TagIdList": [], "TagId": -1, "FilterObject": [], "MinStockAmount": -1,
    "IsShowcaseProduct": -1, "IsOpportunityProduct": -1, "FastShipping": -1,
    "IsNewProduct": -1, "IsBestSeller": -1, "IsDiscountedProduct": -1,
    "IsShippingFree": -1, "IsProductCombine": -1, "MinPrice": 0,
    "MaxPrice": 0, "Point": -1, "SearchKeyword": "", "StrProductIds": "",
    "IsSimilarProduct": False, "RelatedProductId": 0, "ProductKeyword": "",
    "PageContentId": 0, "StrProductIDNotEqual": "", "IsVariantList": -1,
    "IsVideoProduct": -1, "ShowBlokVideo": -1,
    "VideoSetting": {"ShowProductVideo": -1, "AutoPlayVideo": -1},
    "ShowList": 1, "VisibleImageCount": 0, "ShowCounterProduct": -1,
    "ImageSliderActive": True, "ProductListPageId": 0,
    "ShowGiftHintActive": False, "IsInStock": False, "IsPriceRequest": True,
    "IsProductListPage": True, "NonStockShowEnd": 1,
}
ENGLISHHOME_PAGE_TYPE = {1: "CategoryIdList", 2: "BrandIdList", 5: "TagIdList"}
CHAKRA_CATEGORIES = (
    "mobilya", "yatak-odasi", "ev-dekorasyonu", "banyo", "sofra-mutfak",
    "bebek-cocuk/bebek-cocuk-odasi", "kozmetik/oda-kokusu", "kozmetik/camasir-kokusu",
)
TASCI_CATEGORIES = (
    "alarm", "bahce-ve-balkon", "banyo", "beyaz-esya", "dekorasyon-ve-ev-gerecleri",
    "elektrik-ve-aydinlatma", "elektrikli-el-aletleri", "hirdavat-el-aletleri-ve-oto",
    "hobi-boyalari", "insaat-malzemeleri", "isitma-ve-sogutma", "kamp-kapcilik-malzemeleri",
    "kisisel-bakim-setleri", "mobilya", "mutfak", "temizlik", "tesisat-malzemesi",
)
EREYON_CATEGORIES = (
    "kucuk-ev-aletleri-8", "petshop-151", "yapi-market-bahce", "kisisel-bakim-kozmetik",
    "isitma-ve-barbekuler", "ev-yasam-mobilya", "anne-bebek-oyuncak-73",
    "diger-kategoriler-", "oto-aksesuar-206", "kampanyalar",
)
BAYMEDIKAL_CATEGORIES = (
    "akulu-tekerlekli-sandalye", "tekerlekli-sandalyeler", "engelli-pusetler",
    "yurume-gruplari", "banyo-ve-klozet-grubu", "2-motorlu-karyola", "3-motorlu-karyola",
    "4-motorlu-karyola", "ahsap-karyola", "lazimlikli-karyola", "tasima-lifti", "transfer-lifti",
)
ZUHAL_CATEGORIES = (
    "muzik-kitaplari", "resim-ve-heykel-kitaplari", "hobi-kitaplari", "cocuk-kitaplari",
    "bilim-kitaplari", "cizgi-roman", "ekonomi-kitaplari", "edebiyat-kitaplari",
    "fotografcilik-kitaplari", "mimarlik-kitaplari", "psikoloji-kitaplari", "sinema-kitaplari",
    "tarih-kitaplari", "kamp-malzemeleri", "kalem", "defter", "ofis-malzemeleri", "figur",
    "kaykay-ve-scooter", "puzzle", "egitici-oyunlar", "oyuncak", "kutu-oyunlari", "tasma",
)
CARDS = {
    "HanCivata": ("div.main-products-wrapper div.product-layout", ".name a[href]", "img.img-first"),
    "Vestel": ("li.product-list-item-wrap", "a[data-id][href]", "img#product-image"),
    "Korayspor": ("li[data-productid]", "a[title][href]", "img"),
    "Bauhaus": ("li.col-6.col-sm-4", "a[href]", "img.owl-lazy"),
    "Vivense": ("div.product-card[data-product-name], div.product-content[data-product-name]", "", "img.main_image, img"),
    "Afeks": ("div.productItem", "div.productDetail a[href], div.productName a[href]", "img"),
    "Yapimaks": ("div.card", "a[href]", "img[alt]"),
    "TasciYapi": ("div.product-item-container", "a[href]", "img"),
    "Ereyon": ("div.productItem", "div.productName a[href], a[href]", "img"),
    "Baymedikal": ("div.card-product-inner", "a.c-p-i-link[href]", "img"),
    "ZuhalMuzik": ("[data-zm-product]", "figure.zm-card__figure", "figure.zm-card__figure img"),
}
YAPIMAKS_HREF_RE = re.compile(r"-p\d+$")
RETRY_STATUSES = {429, 500, 502, 503, 504}
log = logging.getLogger("image_catalogs")


def routes(store):
    if store == "Ikea":
        # Keep each result set below IKEA's 10,000-item pagination ceiling.
        bounds = [0, 250, 500, 1000, 2000, 3500, 6000, 10000, 20000, 50000, 100000000]
        for lo, hi in zip(bounds, bounds[1:]):
            yield "https://frontendapi.ikea.com.tr/api/search/products", {
                "language": "tr", "storeCode": "331", "priceFrom": lo, "priceTo": f"{hi-.01:.2f}",
                "size": 40, "sortby": "None", "includeFilters": "false", "includeColorVariants": "false"}
    elif store == "ToyzzShop":
        for category in (90, 62, 11, 6, 5, 30, 19, 52, 53, 96, 93, 94, 98, 1204, 97):
            yield f"https://core.toyzzshop.com/api/categories/{category}/products", {"limit": 48, "order": "ocd"}
    elif store == "MadameCoco":
        yield "https://www.madamecoco.com/yeni-urunler/", {"format": "json"}
    elif store == "Chakra":
        for slug in CHAKRA_CATEGORIES:
            yield f"https://www.chakra.com.tr/{slug}/", {}
    elif store == "HanCivata":
        yield "https://hancivata.com/index.php", {"route": "product/search", "search": "", "limit": 100}
    elif store == "Tchibo":
        yield "https://www.tchibo.com.tr/service/categoryfrontend/api/categories/products", {
            "path": "/ev-yasam", "site": "TR", "pageSize": 500}
    elif store == "Vestel":
        for category in (13, 15, 11, 28, 14, 16, 2031, 30, 31, 1996, 40, 39):
            yield "https://www.vestel.com.tr/product/getfilteredproductlistpaged", {
                "categoryID": category, "dropListingPageSize": 1000, "orderOption": "CommentCount",
                "isPartners": "false"}
    elif store == "Korayspor":
        for slug in ("vucut-gelistirme-urunleri", "pilates-yoga-urunleri"):
            yield f"https://www.korayspor.com/{slug}/", {}
    elif store == "Sportive":
        for slug in SPORT_CATEGORIES:
            yield f"https://www.sportive.com.tr/{slug}/", {}
    elif store == "BeymenBeauty":
        yield "https://www.beymen.com/tr/Product/GetFilteredProductList_V2", {
            "currentFacets": (
                "marka_3,cinsiyet_6,alt-kategori_564,urun-cesidi_4,renk_23,"
                "surdurulebilir-urunler_81,koleksiyon-adi_72,fiyat_26,urun-ailesi_67"
            ),
            "urunSayisi": 48, "categoryId": 30894, "includeFacets": "",
            "includeDocuments": "true", "currentScrollCount": 1, "siralama": "akillisiralama",
        }
    elif store == "Bauhaus":
        for slug in BAUHAUS_CATEGORIES:
            yield f"https://www.bauhaus.com.tr/bauhaus-{slug}", {}
    elif store == "Vivense":
        for slug in VIVENSE_CATEGORIES:
            yield f"https://www.vivense.com/{slug}.html", {}
    elif store == "Afeks":
        for slug in AFEKS_CATEGORIES:
            yield f"https://www.afeksyapimarket.com{slug}", {}
    elif store == "Yapimaks":
        yield "https://yapimaks.com/arama", {"q": ""}
    elif store == "TasciYapi":
        for slug in TASCI_CATEGORIES:
            yield f"https://www.tasciyapi.com.tr/kategori/{slug}", {}
    elif store == "Ereyon":
        for slug in EREYON_CATEGORIES:
            yield f"https://www.ereyon.com.tr/{slug}", {}
    elif store == "Baymedikal":
        for slug in BAYMEDIKAL_CATEGORIES:
            yield f"https://www.baymedikal.com/{slug}", {}
    elif store == "LCWHome":
        yield "https://www.lcw.com/marka/lcw-home-b-307", {}


def parse_cards(store, text, base):
    selector, anchor, photo = CARDS[store]
    for card in BeautifulSoup(text, "html.parser").select(selector):
        if store == "Bauhaus":
            link = card.select_one(anchor)
            title = card.select_one("h3.prodName")
            wishlist = card.select_one("span.addToWishlist[data-sku]")
            if not link or not title or not wishlist:
                continue
            sku = wishlist["data-sku"].strip()
            url = urljoin(base, link["href"].strip())
            if not sku.isdigit() or not url.rstrip("/").endswith("-" + sku):
                continue
            # A group thumbnail can depict a different SKU. Keep the URL even without a photo.
            image = ""
            for img in card.select(photo):
                candidate = image_url([img.get("data-src"), img.get("src")], url)
                if candidate and ("/group_" not in candidate or re.search(r"(?<!\d)" + sku + r"(?!\d)", candidate)):
                    image = candidate
                    break
            yield url, title.get_text(strip=True), image
            continue
        if store == "Vivense":
            link = card.select_one("a.product-link[href]")
            href = (card.get("data-url") or (link.get("href") if link else "")).strip()
            name = (card.get("data-product-name") or "").strip()
            if not href or not name:
                continue
            url = urljoin(base, href)
            img = card.select_one("img.main_image") or card.select_one("img.active-img") or card.select_one("img")
            yield url, name, image_url([img.get("data-main-img"), img.get("data-original"),
                                        img.get("data-src"), img.get("src")], url) if img else ""
            continue
        if store == "ZuhalMuzik":
            name = html.unescape(card.get("data-name") or "").strip()
            fig = card.select_one("figure.zm-card__figure")
            href = fig.parent.get("href") if fig and fig.parent and fig.parent.name == "a" else ""
            imgs = fig.select("img") if fig else []
            if not name or not href or not imgs:
                continue
            url = urljoin("https://www.zuhalmuzik.com/", href)
            candidates = [v for img in imgs for v in (img.get("src"), img.get("data-src"))]
            yield url, name, image_url(candidates, url)
            continue
        link, img = card.select_one(anchor), card.select_one(photo)
        if not link or not img or not link.get("href"):
            continue
        if store == "Yapimaks" and not YAPIMAKS_HREF_RE.search(link["href"]):
            continue
        if store == "Vestel":
            title = card.select_one(".product-title span")
            name = title.get_text(strip=True) if title else img.get("alt")
        elif store == "Korayspor":
            name = " ".join(node.get_text(" ", strip=True) for node in
                            card.select('[data-test-id^="product_card_name_"],h3')) or link.get("title")
        elif store == "Afeks":
            name = (link.get("title") or link.get_text(strip=True)).strip()
        elif store == "Yapimaks":
            name = (img.get("alt") or "").strip()
        elif store == "TasciYapi":
            h4 = card.select_one("h4")
            name = h4.get_text(strip=True) if h4 else (link.get("title") or link.get_text(strip=True))
        elif store == "Ereyon":
            name_div = card.select_one("div.productName")
            name = name_div.get_text(strip=True) if name_div else link.get_text(strip=True)
        elif store == "Baymedikal":
            name = " ".join(html.unescape(link.get("title") or link.get_text(strip=True)).split())
        else:
            name = link.get_text(strip=True)
        url = urljoin(base, link["href"])
        yield url, name, image_url([img.get("data-original"), img.get("data-src"), img.get("src")], url)


def sport_listing(text):
    # Next.js streams the category JSON in multiple script tags.
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', text, re.S)
    payload = "".join(json.loads('"' + part + '"') for part in chunks)
    pos = payload.find('{"data":{"pagination"')
    if pos < 0:
        raise ValueError("Sportive category metadata missing")
    return json.JSONDecoder().raw_decode(payload[pos:])[0]["data"]


def lcw_catalog(text):
    marker = "var catalogModel = "
    pos = text.find(marker)
    if pos < 0:
        raise ValueError("LCW catalogModel missing")
    return json.JSONDecoder().raw_decode(text, pos + len(marker))[0]["CatalogList"]


def products(store, data):
    """Yield product link, raw listing name, main image."""
    if store == "Tchibo":
        for item in data["items"]:
            url = urljoin("https://www.tchibo.com.tr", item["productViewUrl"])
            yield url, item.get("title"), image_url(item.get("imageUrlMediumSize"), url)
    elif store == "ToyzzShop":
        for item in data["payload"]["products"]:
            if item.get("slug") and item.get("serial_id"):
                url = f"https://www.toyzzshop.com/{item['slug']}?serial={item['serial_id']}"
                yield url, item.get("title") or item.get("product_name"), image_url(item.get("image_url"), url)
    elif store == "BeymenBeauty":
        for item in (data.get("Data") or {}).get("ProductListingItemList") or []:
            href = item.get("ProductUrl") or ""
            if not href:
                continue
            url = urljoin("https://www.beymen.com/tr/", href)
            name = f"{item.get('BrandName') or ''} {item.get('DisplayName') or ''}".strip()
            raw_img = (item.get("ImageUrl") or "").replace("{width}", "600").replace("{height}", "800")
            yield url, name, image_url(raw_img, url)
    elif store == "EnglishHome":
        for item in data.get("products") or []:
            href = item.get("url") or item.get("defaultUrl") or ""
            if not href:
                continue
            url = urljoin("https://www.englishhome.com", href)
            name = re.sub(r"[\"']", "", item.get("name") or "").strip()
            imgs = [item.get("imageThumbPath")] + [
                p.get("imagePath") for p in (item.get("imageList") or []) if isinstance(p, dict)
            ]
            yield url, name, image_url(imgs, url)
    elif store == "LCWHome":
        for item in data.get("Items") or []:
            href = item.get("ModelUrl") or item.get("SeoUrl") or ""
            if not href:
                continue
            url = urljoin("https://www.lcw.com", href)
            name = " ".join(f"{item.get('Brand') or ''} {item.get('ProductDescription') or ''}".split())
            yield url, name, image_url([item.get("DefaultOptionImageUrl"), item.get("OptionImageUrl")], url)
    else:
        for item in data["products"]:
            if store == "Ikea":
                url = urljoin("https://www.ikea.com.tr", item.get("url") or "")
                name = f"{item.get('title') or ''} {item.get('subTitle') or ''}".strip()
                images = item.get("images") or []
            else:
                base = {
                    "Sportive": "https://www.sportive.com.tr",
                    "Chakra": "https://www.chakra.com.tr",
                }.get(store, "https://www.madamecoco.com")
                url = urljoin(base, item.get("absolute_url") or "")
                name = item.get("name")
                images = item.get("productimage_set") or []
            yield url, name, image_url([p.get("image") for p in images], url)


def _retry_delay(response, attempt, store):
    if response is not None:
        header = (response.headers.get("Retry-After") or "").strip()
        if header.isdigit():
            return min(int(header) + 2, 120)
        if response.status_code == 429:
            return 30 if store == "Ikea" else min(15 * attempt, 90)
    return min(5 * (2 ** (attempt - 1)), 60)


def _get_with_retry(session, url, params=None, headers=None, store="", max_attempts=5, timeout=35,
                    retry_403=False):
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = session.get(url, params=params, headers=headers, timeout=timeout)
            if response.status_code == 404 and store in ("Ikea", "BeymenBeauty"):
                return response
            if response.status_code in RETRY_STATUSES or (retry_403 and response.status_code == 403):
                if attempt < max_attempts:
                    wait = _retry_delay(response, attempt, store)
                    log.warning("%s: HTTP %d on %s (attempt %d/%d), waiting %ds",
                                store, response.status_code, url, attempt, max_attempts, wait)
                    time.sleep(wait)
                    continue
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_attempts:
                wait = _retry_delay(getattr(exc, "response", None), attempt, store)
                log.warning("%s: %s (attempt %d/%d), waiting %ds", store, exc, attempt, max_attempts, wait)
                time.sleep(wait)
                continue
            raise
    raise last_exc


def _collect_lcw(result):
    """LCW's Akamai edge rejects urllib3's ALPN http/1.1 offer; stdlib urllib.request passes."""
    headers = {
        "User-Agent": common.USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "tr-TR,tr;q=0.9",
        "Accept-Encoding": "gzip",
    }
    base = "https://www.lcw.com/marka/lcw-home-b-307"
    page, count = 1, 1
    while page <= count:
        url = base if page == 1 else f"{base}?sayfa={page}"
        time.sleep(1.5)
        data = None
        for attempt in range(1, 5):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=45) as resp:
                    body = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                data = lcw_catalog(body.decode("utf-8", "replace"))
                break
            except (urllib.error.URLError, OSError, ValueError) as exc:
                if attempt < 4:
                    wait = 5 * (2 ** (attempt - 1))
                    log.warning("LCWHome: page %d failed (%s), retrying in %ds", page, exc, wait)
                    time.sleep(wait)
                else:
                    log.warning("LCWHome: catalog interrupted at page %d (%s)", page, exc)
                    return result
        if data.get("PageIndex") != page:
            break
        count = int(data.get("PageCount") or count)
        for link, name, photo in products("LCWHome", data):
            if name and photo:
                result[link] = (name, photo)
        page += 1
    log.info("LCWHome: %d catalog records", len(result))
    return result


def _collect_englishhome(session, result):
    base = "https://www.englishhome.com"
    api = f"{base}/api/product/GetProductList"
    for slug in ENGLISHHOME_CATEGORIES:
        time.sleep(1)
        try:
            resp = _get_with_retry(session, f"{base}/{slug}", store="EnglishHome")
            start = resp.text.index("{", resp.text.index("var productsModel"))
            model, _ = json.JSONDecoder().raw_decode(resp.text, start)
        except (requests.RequestException, ValueError, KeyError) as exc:
            log.warning("EnglishHome: category %s skipped (%s)", slug, exc)
            continue
        field = ENGLISHHOME_PAGE_TYPE.get(model.get("pageType"))
        if not field:
            continue
        flt = dict(ENGLISHHOME_BASE_FILTER, **{field: [model["targetId"]]})
        page, count = 1, 1
        while page <= count:
            time.sleep(1)
            paging = {"PageItemCount": 0, "PageNumber": page, "OrderBy": "uk.ID", "OrderDirection": "DESC"}
            params = {
                "c": "trtry0000",
                "FilterJson": json.dumps(flt, separators=(",", ":")),
                "PagingJson": json.dumps(paging, separators=(",", ":")),
                "CreateFilter": "false", "TransitionOrder": 0,
                "PageType": model["pageType"], "PageId": model["targetId"],
            }
            try:
                r = _get_with_retry(
                    session, api, params=params,
                    headers={"X-Requested-With": "XMLHttpRequest", "Referer": f"{base}/"},
                    store="EnglishHome",
                )
                data = r.json()
                if data.get("isError"):
                    raise ValueError(data.get("errorMessage") or "API error")
            except (requests.RequestException, ValueError) as exc:
                log.warning("EnglishHome: %s page %d interrupted (%s)", slug, page, exc)
                break
            total = int(data.get("totalProductCount") or 0)
            per_page = int(data.get("productCountPerPage") or 1)
            count = math.ceil(total / per_page) if total else page
            batch = list(products("EnglishHome", data))
            for link, name, photo in batch:
                if name and photo:
                    result[link] = (name, photo)
            if not batch:
                break
            page += 1
        log.info("EnglishHome: %d catalog records after %s", len(result), slug)
    return result


def _collect_zuhal(session, result):
    base = "https://www.zuhalmuzik.com"
    for slug in ZUHAL_CATEGORIES:
        cat_url = f"{base}/{slug}"
        time.sleep(1.5)
        try:
            r = _get_with_retry(session, cat_url, store="ZuhalMuzik")
        except requests.RequestException as exc:
            log.warning("ZuhalMuzik: category %s skipped (%s)", slug, exc)
            continue
        m_id = re.search(r"categorybar_id\s*[:=]\s*['\"]?(\d+)", r.text, re.I)
        m_tot = re.search(r"products_total\s*=\s*Number\(\s*['\"]?(\d+)", r.text, re.I)
        if not m_id:
            continue
        cat_id = int(m_id.group(1))
        total = int(m_tot.group(1)) if m_tot else 0
        if not total:
            continue
        seen_cat = set()
        page = 1
        while page <= 200:
            time.sleep(1.5)
            try:
                r2 = _get_with_retry(
                    session, f"{base}/urun",
                    params={"category": cat_id, "page": page},
                    headers={"Referer": cat_url, "X-Requested-With": "XMLHttpRequest",
                             "Accept": "application/json, text/plain, */*"},
                    store="ZuhalMuzik",
                )
                payload = r2.json()
            except (requests.RequestException, ValueError) as exc:
                log.warning("ZuhalMuzik: %s page %d interrupted (%s)", slug, page, exc)
                break
            batch = list(parse_cards("ZuhalMuzik", payload.get("view") or "", base))
            added = 0
            for link, name, photo in batch:
                if link not in seen_cat:
                    seen_cat.add(link)
                    added += 1
                if name and photo:
                    result[link] = (name, photo)
            if not batch or added == 0 or len(seen_cat) >= total:
                break
            page += 1
        log.info("ZuhalMuzik: %d catalog records after %s", len(result), slug)
    return result


def collect(store):
    """Collect all pages before matching so different variants with the same title can be skipped."""
    result = {}
    if store == "LCWHome":
        return _collect_lcw(result)
    with requests.Session() as session:
        session.headers.update({"User-Agent": common.USER_AGENT, "Accept-Language": "tr-TR,tr;q=0.9"})
        if store == "Ikea":
            session.headers.update({
                "X-Bone-Language": "tr", "X-Channel": "WebSite", "X-Version": "V2",
                "Origin": "https://www.ikea.com.tr", "Referer": "https://www.ikea.com.tr/",
                "Accept": "application/json",
            })
        elif store == "Vestel":
            session.headers.update({"X-Requested-With": "XMLHttpRequest"})
        elif store == "BeymenBeauty":
            session.headers.update({
                "Accept": "application/json", "X-Requested-With": "XMLHttpRequest",
                "Referer": "https://www.beymen.com/tr",
            })
        elif store == "Chakra":
            session.headers.update({"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
        elif store == "Vivense":
            session.headers.update({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Referer": "https://www.vivense.com/",
            })

        if store == "EnglishHome":
            return _collect_englishhome(session, result)
        if store == "ZuhalMuzik":
            return _collect_zuhal(session, result)

        delay = {"Bauhaus": 2.0, "Ikea": 2.5, "BeymenBeauty": 0.25, "Yapimaks": 1.5, "Vivense": 1.0,
                 "TasciYapi": 1.5, "Afeks": 1.0, "Ereyon": 1.0, "Chakra": 1.0, "Baymedikal": 1.0}.get(store, 1.0)
        max_pages = 700 if store == "BeymenBeauty" else 501
        for url, params in routes(store):
            seen_route = set()
            for page in range(1, max_pages):
                time.sleep(delay)
                try:
                    req_url = url
                    if store == "TasciYapi":
                        req_url = url if page == 1 else f"{url}/sayfa/{(page - 1) * 15}"
                        query = {}
                    elif store == "Bauhaus":
                        query = {"pg": page}
                    elif store == "Vivense":
                        query = {"page": page, "sort": "newest"}
                    elif store in ("Afeks", "Ereyon", "Baymedikal"):
                        query = {} if page == 1 else {"sayfa": page}
                    elif store == "BeymenBeauty":
                        query = {"sayfa": page}
                    elif store in ("Sportive", "Korayspor", "Chakra") and page == 1:
                        query = {}
                    else:
                        query = {"page": page}
                    response = _get_with_retry(
                        session, req_url, params={**params, **query}, store=store,
                        retry_403=(store == "Vivense"), max_attempts=1 if store == "Bauhaus" else 5,
                    )
                    if response.status_code == 404 and store in ("Ikea", "BeymenBeauty"):
                        break
                    if store in CARDS:
                        batch = list(parse_cards(store, response.content.decode("utf-8", "replace"), req_url))
                        if store == "HanCivata":
                            count = page + 1 if len(batch) == 100 else page
                        elif store == "Bauhaus":
                            # Some cards have truncated links. Use the pager, not the parsed batch size.
                            pattern = re.escape(url.rsplit("/", 1)[-1]) + r"\?pg=(\d+)"
                            count = max([page] + [int(n) for n in re.findall(pattern, response.text)])
                        elif store in ("Vivense", "Afeks", "Yapimaks", "TasciYapi", "Ereyon", "Baymedikal"):
                            count = max_pages
                        else:
                            count = page
                    else:
                        data = sport_listing(response.content.decode()) if store == "Sportive" else response.json()
                        batch = list(products(store, data))
                        if store == "Ikea":
                            count = (data["total"] + 39) // 40
                        elif store == "ToyzzShop":
                            count = int(data["pagination"]["pageCount"])
                        elif store == "Tchibo":
                            count = (int(data["metadata"]["numFound"]) + 499) // 500
                        elif store == "BeymenBeauty":
                            count = max_pages
                        elif store == "Chakra":
                            if int(data["pagination"].get("current_page") or 0) != page:
                                break
                            count = int(data["pagination"]["num_pages"])
                        else:
                            count = int(data["pagination"]["num_pages"])
                except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
                    log.warning("%s: catalog interrupted at %s page %s (%s)", store, url, page, exc)
                    status = getattr(getattr(exc, "response", None), "status_code", None)
                    if store in ("Bauhaus", "Vivense") and status in (403, 429):
                        return {}  # A partial catalog cannot prove a title is unique.
                    break
                new_in_route = 0
                for link, name, photo in batch:
                    if link not in seen_route:
                        seen_route.add(link)
                        new_in_route += 1
                    if name and (photo or store in ("Bauhaus", "Vivense")):
                        result[link] = (name, photo)
                if page >= count or not batch:
                    break
                if store in ("Bauhaus", "Vivense", "Afeks", "Yapimaks", "TasciYapi", "Ereyon", "Baymedikal", "BeymenBeauty") and new_in_route == 0:
                    break
            log.info("%s: %d catalog records", store, len(result))
    return result
