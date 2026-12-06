from urllib.parse import urljoin

from bs4 import BeautifulSoup

from analyzers.models import CrawlResult

SKIP_PREFIXES = ("mailto:", "tel:", "javascript:", "data:", "#")


class Crawler:
    def __init__(self, storage, config):
        self.storage = storage
        self.config = config

    def run(self):
        result = CrawlResult()
        start = self.storage.base_url
        queue = [(start, 0)]
        seen = {self.storage.normalize(start)}
        redirects = {}

        for url in self.storage.sitemap_urls():
            url = self.storage.normalize(url)
            if self.storage.in_scope(url) and url not in seen:
                seen.add(url)
                queue.append((url, 1))

        while queue:
            if len(result.pages) >= self.config.max_pages:
                break
            url, depth = queue.pop(0)
            page = self.storage.fetch(url, depth=depth)
            if page is None:
                result.broken.append({"url": url, "depth": depth})
                continue

            redirects[url] = page.final_url

            if page.status >= 400:
                result.broken.append({
                    "url": page.final_url,
                    "status": page.status,
                    "depth": depth,
                })
                continue

            result.pages[page.final_url] = page
            result.graph.setdefault(page.final_url, set())

            if page.is_binary:
                continue

            if self.is_xml(page):
                continue

            soup = BeautifulSoup(page.content, "html.parser")
            for link in self.links(soup):
                if not link or link.startswith(SKIP_PREFIXES):
                    continue
                target = self.storage.normalize(urljoin(page.final_url, link))
                if not target or not self.storage.in_scope(target):
                    continue
                result.graph[page.final_url].add(target)
                if depth < self.config.max_depth and target not in seen:
                    seen.add(target)
                    queue.append((target, depth + 1))

            for asset in self.assets(soup, page.final_url):
                result.assets.add(asset)

        self.fix_graph(result, redirects)
        return result

    @staticmethod
    def is_xml(page): #xml/json нельзя разбирать html-парсером
        content_type = page.content_type.lower()
        if "xml" in content_type or "json" in content_type:
            return True
        content = page.content if isinstance(page.content, str) else ""
        return content.lstrip().startswith("<?xml")

    def links(self, soup):
        for tag in soup.find_all("a", href=True):
            yield tag["href"].strip() 

    def assets(self, soup, base_url):
        found = set()
        for link in soup.find_all("link"):
            rel = " ".join(link.get("rel") or []).lower()
            href = link.get("href")
            if href and any(token in rel for token in ("stylesheet", "icon", "preload", "manifest")):
                found.add(urljoin(base_url, href.strip()))
        selectors = (
            ("script", "src"),
            ("img", "src"),
            ("img", "data-src"),
            ("source", "src"),
            ("video", "src"),
            ("video", "poster"),
            ("audio", "src"),
        )
        for tag_name, attribute in selectors:
            for tag in soup.find_all(tag_name):
                value = tag.get(attribute)
                if value:
                    found.add(urljoin(base_url, value.strip()))
        for tag in soup.find_all(["img", "source"]):
            value = tag.get("srcset")
            if value:
                for item in value.split(","):
                    candidate = item.strip().split(" ")[0]
                    if candidate:
                        found.add(urljoin(base_url, candidate))
        return found

    def fix_graph(self, result, redirects):
        for node, edges in list(result.graph.items()):
            fixed = set()
            for target in edges:
                final = redirects.get(target, target)
                if final != node:
                    fixed.add(final)
            result.graph[node] = fixed
        for edges in list(result.graph.values()):
            for target in edges:
                result.graph.setdefault(target, set())

# кнопки, формы, java не обходятся
