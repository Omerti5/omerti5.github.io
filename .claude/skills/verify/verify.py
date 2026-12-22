import json, pathlib, sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[3]
SITE = "omerti5.github.io"
VOID = set("area base br col embed hr img input link meta source track wbr".split())
errors, warnings = [], []
OG_WARN_ONLY = {"index.html", "privacy.html"}  # CeTan tool pages: missing OG is only reported


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path, self.stack, self.ids, self.links, self.og, self.ld = path, [], [], [], {}, None

    def err(self, msg):
        errors.append(f"{self.path.relative_to(ROOT)}:{self.getpos()[0]}: {msg}")

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if len(a) != len(attrs):
            self.err(f"duplicate attribute in <{tag}>")
        if a.get("id"):
            if a["id"] in self.ids:
                self.err(f"duplicate id '{a['id']}'")
            self.ids.append(a["id"])
        self.links += [a[k] for k in ("href", "src", "poster") if a.get(k)]
        if tag == "meta" and a.get("property", "").startswith("og:"):
            self.og[a["property"]] = a.get("content") or ""
        if tag == "script" and a.get("type") == "application/ld+json":
            self.ld = ""
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_data(self, data):
        if self.ld is not None:
            self.ld += data

    def handle_endtag(self, tag):
        if tag == "script" and self.ld is not None:
            try:
                json.loads(self.ld)
            except ValueError as e:
                self.err(f"invalid JSON-LD: {e}")
            self.ld = None
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.err(f"</{tag}> does not match <{self.stack[-1] if self.stack else 'nothing'}>")
            if tag not in self.stack:
                return
        while self.stack.pop() != tag:
            pass


def target(page, url):
    """Local file for an internal URL, None for external ones."""
    u = urlsplit(url)
    if u.scheme not in ("", "http", "https") or (u.netloc and u.netloc.lower() != SITE):
        return None
    if not u.path:
        return ROOT / "index.html" if u.netloc else page
    base = ROOT if u.netloc or u.path.startswith("/") else page.parent
    p = base / unquote(u.path).lstrip("/")
    return p / "index.html" if p.is_dir() else p


def exact(p):
    """exists() with case check: GitHub Pages is case sensitive, Windows is not."""
    p = p.resolve()
    if not p.is_file() or ROOT not in p.parents:
        return False
    cur = ROOT
    for part in p.relative_to(ROOT).parts:
        if part not in [c.name for c in cur.iterdir()]:
            return False
        cur = cur / part
    return True


pages = [p for p in ROOT.rglob("*.html") if not any(x.startswith(".") for x in p.relative_to(ROOT).parts)]
for path in pages:
    text = path.read_text(encoding="utf-8-sig")
    page = Page(path)
    if not text.lstrip().lower().startswith("<!doctype html"):
        page.err("missing <!DOCTYPE html>")
    page.feed(text)
    page.close()
    if page.stack:
        page.err(f"unclosed tags: {page.stack}")
    for url in page.links + [v for k, v in page.og.items() if k in ("og:image", "og:url")]:
        t = target(path, url)
        if t is None:
            continue
        frag = urlsplit(url).fragment
        if not exact(t):
            page.err(f"broken internal path: {url}")
        elif frag and t.resolve() == path.resolve() and frag not in page.ids:
            page.err(f"missing anchor: #{frag}")
    for key in ("og:title", "og:description", "og:image", "og:url"):
        if not page.og.get(key):
            out = warnings if path.relative_to(ROOT).as_posix() in OG_WARN_ONLY else errors
            out.append(f"{path.relative_to(ROOT)}: missing {key}")

for w in warnings:
    print("WARN", w)
print("\n".join(errors) or f"OK: {len(pages)} pages, {len(warnings)} warnings")
sys.exit(1 if errors else 0)
