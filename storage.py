import time
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser

import requests

from analyzers.models import Config, Page


class Storage:
    def __init__(self, config: Config):
        self.config = config
        self.base_url = config.url
        self.domain = urlparse(config.url).netloc
        self.pages = {}
        self.assets = {}
        self.robots_text = None
        self._robots = None
        self._robots_loaded = False
        self._sitemap_urls = None
        # self._tls_cache = {}
        self._last_request = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.user_agent})

    def _log(self, message):
        logger = self.config.logger
        if logger is not None:
            logger.log(message)

    def ping(self):
        try:
            self.session.get(self.config.url, timeout=self.config.timeout)
            return True
        except requests.exceptions.RequestException:
            return False

    def normalize(self, url):
        return urldefrag(url)[0]

    def get(self, url):
        return self.pages.get(self.normalize(url))
 
    def in_scope(self, url): #проверка является ли url в аргументе частью сайта цели
        host = urlparse(url).netloc.lower()
        base = self.domain.lower()
        if not host:
            return False
        if host == base:
            return True
        return host.removeprefix("www.") == base.removeprefix("www.")

    def allowed_by_robots(self, url):
        if not self.config.respect_robots:
            return True
        if not self._robots_loaded:
            self.load_robots()
        if self._robots is None:
            return True
        try:
            return self._robots.can_fetch(self.config.user_agent, url)
        except Exception:
            return True

    def load_robots(self):
        self._robots_loaded = True
        robots_url = urljoin(self.base_url, "/robots.txt")
        page = self.fetch(robots_url, check_robots=False)
        if page is None or page.status != 200:
            self.robots_text = ""
            self._log(f"robots: не найден ({robots_url})")
            return
        self.robots_text = page.content if isinstance(page.content, str) else ""
        self._log(f"robots: загружен, {len(self.robots_text)} символов")
        parser = RobotFileParser()
        try:
            parser.parse(self.robots_text.splitlines())
            self._robots = parser
        except Exception:
            self._robots = None

    def sitemap_urls(self): #url страниц из sitemap, включая вложенные sitemapindex
        if self._sitemap_urls is not None:
            return self._sitemap_urls
        if not self._robots_loaded:
            self.load_robots()

        sitemaps = list(self._robots.site_maps() or []) if self._robots else []
        if not sitemaps:
            default_sitemap = urljoin(self.base_url, "/sitemap.xml")
            page = self.fetch(default_sitemap, check_robots=False)
            if page and page.status == 200:
                sitemaps.append(default_sitemap)

        sitemaps = self._unique(sitemaps)
        self._log(f"sitemap: источников={len(sitemaps)}")
        queue = list(sitemaps)
        visited = set()
        urls = []
        seen_urls = set()

        while queue and len(urls) < 2000 and len(visited) < 100:
            sitemap = queue.pop(0)
            if sitemap in visited:
                continue
            visited.add(sitemap)
            self._log(
                f"sitemap: загрузка {sitemap} (queue={len(queue)}, urls={len(urls)})"
            )

            page = self.fetch(sitemap, check_robots=False)
            if page is None or page.status != 200 or not isinstance(page.content, str):
                continue

            root = self._parse_xml(page.content)
            if root is None:
                continue

            kind = root.tag.split("}")[-1]
            locs = [
                (element.text or "").strip()
                for element in root.iter()
                if element.tag.split("}")[-1] == "loc"
                and (element.text or "").strip()
            ]

            if kind == "sitemapindex":
                for loc in locs:
                    if loc not in visited:
                        queue.append(loc)
            else:
                for loc in locs:
                    if loc not in seen_urls:
                        seen_urls.add(loc)
                        urls.append(loc)
                    if len(urls) >= 2000:
                        break

        self._sitemap_urls = urls[:2000]
        self._log(f"sitemap: собрано {len(self._sitemap_urls)} url")
        return self._sitemap_urls

    @staticmethod
    def _unique(items): #убрать повторы, сохранив порядок
        result = []
        seen = set()
        for item in items:
            if item not in seen:
                seen.add(item)
                result.append(item)
        return result

    @staticmethod
    def _parse_xml(text):
        try:
            return ET.fromstring(text)
        except ET.ParseError:
            try:
                return ET.fromstring(text.lstrip("\ufeff \r\n\t"))
            except ET.ParseError:
                return None

    def sleep(self):
        delay = self.config.delay / 1000.0
        if delay <= 0:
            return
        elapsed = time.time() - self._last_request
        if elapsed < delay:
            time.sleep(delay - elapsed)

    def request(self, url, check_robots=True, allow_redirects=True):
        if check_robots and not self.allowed_by_robots(url):
            return None
        for attempt in range(3):
            self.sleep()
            try:
                response = self.session.get(
                    url,
                    timeout=self.config.timeout,
                    allow_redirects=allow_redirects,
                )
                self._last_request = time.time()
                return response
            except requests.exceptions.RequestException as exc:
                self._last_request = time.time()
                self._log(
                    f"request: ошибка attempt={attempt + 1}/3 {url}: "
                    f"{type(exc).__name__}: {exc}"
                )
                if attempt == 2:
                    return None
                time.sleep(0.5)
        return None

    def fetch(self, url, depth=0, check_robots=True, allow_redirects=True): #достать. Если такая страница уже есть - берёт из кэша, если нет - качает
        url = self.normalize(url)
        cached = self.pages.get(url)
        if cached is not None:
            self._log(f"fetch: cache hit {url}")
            return cached

        self._log(f"fetch: запрос {url}")
        response = self.request(url, check_robots=check_robots, allow_redirects=allow_redirects)
        if response is None:
            self._log(f"fetch: нет ответа для {url}")
            return None

        content_type = response.headers.get("Content-Type", "").lower()
        textual = (
            content_type.startswith("text/")
            or "json" in content_type
            or "xml" in content_type
            or "javascript" in content_type
            or content_type == ""
        )
        is_binary = not textual
        content = response.content if is_binary else response.text

        page = Page(
            url=url,
            status=response.status_code,
            final_url=response.url,
            headers=dict(response.headers),
            cookies=self.cookies(response),
            content=content,
            is_binary=is_binary,
            size=len(response.content),
            elapsed_ms=int(response.elapsed.total_seconds() * 1000),
            depth=depth,
            redirect_chain=[r.url for r in response.history],
        )
        self.pages[url] = page
        self.pages[page.final_url] = page
        self._log(
            f"fetch: status={page.status} final_url={page.final_url} "
            f"size={page.size} url={url}"
        )
        return page

    def fetch_bytes(self, url, check_robots=True):
        url = self.normalize(url)
        if url in self.assets:
            return self.assets[url]
        response = self.request(url, check_robots=check_robots)
        if response is None:
            return None
        self.assets[url] = response.content
        return response.content

    def cookies(self, response):
        result = []
        try:
            for cookie in response.cookies:
                result.append({
                    "name": cookie.name,
                    "value": cookie.value,
                    "secure": cookie.secure,
                    "httponly": cookie.has_nonstandard_attr("HttpOnly"),
                    "samesite": cookie.get_nonstandard_attr("SameSite"),
                    "domain": cookie.domain,
                    "path": cookie.path,
                })
        except Exception:
            pass
        return result

    # def _tls_info(self, response):
    #     if not response.url.startswith("https"):
    #         return None
    #     parsed = urlparse(response.url)
    #     host = parsed.hostname or ""
    #     if host in self._tls_cache:
    #         return self._tls_cache[host]
    #
    #     cert = self._peer_cert(response)
    #     if not cert:
    #         cert = self._fetch_cert(host, parsed.port or 443)
    #
    #     info = None
    #     if cert:
    #         info = {
    #             "subject": self._name(cert.get("subject", ())),
    #             "issuer": self._name(cert.get("issuer", ())),
    #             "not_before": cert.get("notBefore"),
    #             "not_after": cert.get("notAfter"),
    #             "san": [value for kind, value in cert.get("subjectAltName", ())],
    #         }
    #     self._tls_cache[host] = info
    #     return info
    #
    # @staticmethod
    # def _peer_cert(response):
    #     try:
    #         raw = response.raw
    #         connection = getattr(raw, "_connection", None) or getattr(raw, "connection", None)
    #         sock = getattr(connection, "sock", None)
    #         return sock.getpeercert() if sock is not None else None
    #     except Exception:
    #         return None
    #
    # def _fetch_cert(self, host, port):
    #     import socket
    #     import ssl
    #     try:
    #         context = ssl.create_default_context()
    #         with socket.create_connection((host, port), timeout=self.config.timeout) as sock:
    #             with context.wrap_socket(sock, server_hostname=host) as tls:
    #                 return tls.getpeercert()
    #     except Exception:
    #         return None
    #
    # @staticmethod
    # def _name(parts):
    #     result = {}
    #     for item in parts:
    #         for key, value in item:
    #             result[key] = value
    #     return result
