from urllib.parse import quote, unquote, urlparse

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

router = APIRouter(prefix="/crawler")

SOURCE_LIMIT = 500_000


def find_cached(storage, url):
    if storage is None:
        return None
    page = storage.pages.get(url)
    if page is None:
        page = storage.pages.get(storage.normalize(url))
    return page


def collect_endpoints(crawl, storage):
    endpoints = {}
    if crawl is None:
        return endpoints
    for url in crawl.pages:
        endpoints[url] = "ok"
    for source, targets in crawl.graph.items():
        for url in (source, *targets):
            if url in endpoints:
                continue
            page = find_cached(storage, url)
            if page is None:
                endpoints[url] = "found"
            elif page.status >= 400:
                endpoints[url] = "broken"
            else:
                endpoints[url] = "ok"
    for item in crawl.broken:
        endpoints[item["url"] if isinstance(item, dict) else item] = "broken"
    return endpoints


def build_tree(endpoints, root_name):
    root = {"name": root_name, "urls": [], "children": {}}
    for url, kind in endpoints.items():
        parsed = urlparse(url)
        node = root
        for part in (unquote(segment) for segment in parsed.path.split("/") if segment):
            node = node["children"].setdefault(
                part, {"name": part, "urls": [], "children": {}}
            )
        if parsed.query:
            label = "?" + parsed.query
            node = node["children"].setdefault(
                label, {"name": label, "urls": [], "children": {}}
            )
        node["urls"].append({"url": url, "kind": kind, "href": quote(url, safe="")})
    return finalize(root)


def finalize(node):
    children = [finalize(child) for child in node["children"].values()]
    children.sort(key=lambda item: (not item["children"], item["name"].lower()))
    return {"name": node["name"], "urls": node["urls"], "children": children}


def summarize(endpoints, crawl):
    summary = {
        "all": len(endpoints),
        "ok": 0,
        "found": 0,
        "broken": 0,
        "assets": len(crawl.assets) if crawl is not None else 0,
    }
    for kind in endpoints.values():
        summary[kind] += 1
    return summary


def link_items(links):
    return [{"url": link, "href": quote(link, safe="")} for link in links]


@router.get("")
def crawler(request: Request):
    server = request.app.state.server
    orchestrator = server.orchestrator
    crawl = orchestrator.ctx.crawl
    endpoints = collect_endpoints(crawl, orchestrator.storage)
    return server.render(
        request,
        "crawler.html",
        {
            "title": "краулер",
            "username": "краулер",
            "tree": build_tree(endpoints, orchestrator.storage.domain),
            "summary": summarize(endpoints, crawl),
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.get("/page")
def page_detail(request: Request, url: str = ""):
    server = request.app.state.server
    orchestrator = server.orchestrator
    crawl = orchestrator.ctx.crawl
    storage = orchestrator.storage

    page = crawl.pages.get(url) if crawl is not None else None
    if page is None:
        page = find_cached(storage, url)

    broken = None
    if crawl is not None:
        for item in crawl.broken:
            item_url = item["url"] if isinstance(item, dict) else item
            if item_url == url:
                broken = item if isinstance(item, dict) else {"url": item}
                break

    if broken is not None or (page is not None and page.status >= 400):
        kind = "broken"
    elif page is not None:
        kind = "ok"
    else:
        kind = "found"

    source = None
    truncated = False
    if page is not None and not page.is_binary and isinstance(page.content, str):
        source = page.content
        if len(source) > SOURCE_LIMIT:
            source = source[:SOURCE_LIMIT]
            truncated = True

    outgoing = []
    incoming = []
    if crawl is not None:
        keys = {url}
        if page is not None:
            keys.add(page.final_url)
        outgoing = sorted({
            target for key in keys for target in crawl.graph.get(key, set())
        })
        incoming = sorted({
            source_url
            for source_url, targets in crawl.graph.items()
            if keys & targets
        })

    broken_status = None
    broken_depth = None
    if isinstance(broken, dict):
        broken_status = broken.get("status")
        broken_depth = broken.get("depth")
    elif page is not None and page.status >= 400:
        broken_status = page.status
        broken_depth = page.depth

    return server.render(
        request,
        "crawler_page.html",
        {
            "title": "краулер — " + url,
            "username": "краулер",
            "url": url,
            "url_href": quote(url, safe=""),
            "error": request.query_params.get("error", ""),
            "saved": request.query_params.get("saved", ""),
            "kind": kind,
            "page": page,
            "broken_status": broken_status,
            "broken_depth": broken_depth,
            "source": source,
            "truncated": truncated,
            "outgoing": link_items(outgoing),
            "incoming": link_items(incoming),
        },
    )


@router.post("/load")
def load_page(request: Request, url: str = ""):
    server = request.app.state.server
    orchestrator = server.orchestrator
    crawl = orchestrator.ctx.crawl
    storage = orchestrator.storage
    href = quote(url, safe="")

    if crawl is None or url not in collect_endpoints(crawl, storage):
        return RedirectResponse(f"/crawler/page?url={href}&error=unknown", status_code=303)

    page = storage.fetch(url, depth=0)
    if page is None:
        return RedirectResponse(f"/crawler/page?url={href}&error=load", status_code=303)

    return RedirectResponse(
        f"/crawler/page?url={quote(page.final_url, safe='')}", status_code=303
    )

@router.post("/save_page")
def save_page(request: Request, url: str = ""):
    server = request.app.state.server
    orchestrator = server.orchestrator
    orchestrator.save_page(url)
    return RedirectResponse(
        f"/crawler/page?url={quote(url, safe='')}&saved=1", status_code=303
    )


@router.post("/save")
def save_crawl(request: Request):
    server = request.app.state.server
    orchestrator = server.orchestrator
    orchestrator.save_crawl()
    return RedirectResponse("/crawler?saved=1", status_code=303)
    