"""Product photos from retailer metadata. This module never reads a barcode."""
import html
import json
import re
from urllib.parse import urljoin, urlsplit, unquote

from bs4 import BeautifulSoup, SoupStrainer

PLACEHOLDER = re.compile(
    r"(?:^|[/_.?= -])(?:logo|favicon|spinner|transparent|blank|spacer|placeholder|"
    r"no[-_ +]?(?:image|photo|pic)|default(?:[-_]?image)?|gorsel[-_]?yok|resim[-_]?yok|"
    r"(?:gorsel|resim)[-_]?hazirlaniyor|image[-_]?not[-_]?found)(?:[/?_. &-]|$)", re.I)
METADATA = SoupStrainer(["meta", "link", "script", "img"])


def image_url(value, base=""):
    """Return the first usable HTTP(S) URL, including schema.org ImageObject values."""
    if isinstance(value, dict):
        value = [value.get(k) for k in ("contentUrl", "url", "@id")]
    if isinstance(value, list):
        for item in value:
            url = image_url(item, base)
            if url:
                return url
        return ""
    if not isinstance(value, str):
        return ""
    raw = html.unescape(value.strip())
    if not raw or raw.startswith(("#", "?")) or raw.lower() in {"null", "none", "undefined"}:
        return ""
    try:
        if raw.lower().startswith(("http:", "https:")) and not urlsplit(raw).hostname:
            return ""
        url = urljoin(base, raw).split("#", 1)[0]
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username
                or not parts.path.strip("/") or url == base or any(c.isspace() for c in parts.netloc)
                or parts.hostname in ("placehold.co", "via.placeholder.com")
                or parts.path.lower().endswith((".html", ".htm", ".svg", ".ico"))
                or PLACEHOLDER.search(unquote(parts.path)) or PLACEHOLDER.search(unquote(parts.query))):
            return ""
    except ValueError:
        return ""
    return url.replace(" ", "%20")


def products(data):
    """Only top-level products, graph entries and mainEntity, never related items."""
    if isinstance(data, list):
        for item in data:
            yield from products(item)
    elif isinstance(data, dict):
        kind = data.get("@type", "")
        if kind == "Product" or isinstance(kind, list) and "Product" in kind:
            yield data
        else:
            yield from products(data.get("mainEntity"))
            yield from products(data.get("@graph"))


def page_image(page, url=""):
    soup = BeautifulSoup(page, "html.parser", parse_only=METADATA)
    found = []
    for node in soup.find_all("script", type=re.compile(r"application/ld\+json", re.I)):
        try:
            found.extend(products(json.loads(node.string or "", strict=False)))
        except (ValueError, RecursionError):
            continue
    if len(found) > 1:
        found = [p for p in found if url and urljoin(url, str(p.get("url") or "#missing")) == url]
    if len(found) == 1:
        image = image_url(found[0].get("image"), url)
        if image:
            return image
    for selector in ('meta[property="og:image"]', 'meta[property="og:image:secure_url"]',
                     'meta[name="twitter:image"]', 'link[rel="image_src"]',
                     'meta[itemprop="image"]', 'img[itemprop="image"]', 'img#product-image'):
        for node in soup.select(selector):
            image = image_url([node.get(k) for k in ("content", "href", "data-zoom-image",
                                                     "data-src", "src")], url)
            if image:
                return image
    return ""
