import time
from datetime import datetime

from analyzers.models import Analyzer, Context, SiteReport
from analyzers.crawler import Crawler

from report.builder import ReportBuilder


class Orchestrator:
    def __init__(self, config, storage):
        self.config = config
        self.storage = storage
        self.ctx = Context(config, self.storage)
        self.report_builder = ReportBuilder(self.config)
        #self.report = None

    def run(self):
        logger = self.config.logger

        def log(message):
            if logger is not None:
                logger.log(message)

        #report = SiteReport(self.config.url)
        #self.report = report
        started = time.time()
        #report.started_at = datetime.fromtimestamp(started).isoformat(timespec="seconds")

        log(f"orchestrator: загрузка корневой страницы {self.config.url}")
        root = self.storage.fetch(self.config.url, depth=0)
        if root is None:
            #report.errors["fetch"] = "не удалось загрузить корневую страницу"
            #report.duration_s = round(time.time() - started, 2)
            log("orchestrator: не удалось загрузить корневую страницу")
            return None

        log(
            f"orchestrator: старт обхода "
            f"(max_pages={self.config.max_pages}, max_depth={self.config.max_depth})"
        )
        try:
            self.ctx.crawl = Crawler(self.storage, self.config).run()
        except Exception as exc:
            self.ctx.crawl = None
            log(f"orchestrator: обход завершился ошибкой {type(exc).__name__}: {exc}")
            #report.errors["crawl"] = f"{type(exc).__name__}: {exc}"
        pages = len(self.ctx.crawl.pages) if self.ctx.crawl else 0
        log(
            f"orchestrator: обход готов, страниц={pages}, "
            f"время={round(time.time() - started, 2)}с"
        )
        return self.ctx.crawl

    def save_crawl(self):

        crawl = self.ctx.crawl
        if crawl is None:
            raise ValueError("нет результатов обхода для сохранения")

        endpoints = set(crawl.pages)
        for source, targets in crawl.graph.items():
            endpoints.add(source)
            endpoints.update(targets)

        data = {
            "endpoints": sorted(endpoints),
            "assets": sorted(crawl.assets),
            "broken": sorted(
                item["url"] if isinstance(item, dict) else item
                for item in crawl.broken
            ),
        }
        self.report_builder.save("crawl", data)
        return True
    def save_page(self, url):
        page = self.storage.fetch(url, depth=0)
        if page is None:
            return

        raw = page.url.split("://", 1)[-1]
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in raw)
        safe = safe.strip("_")[:120] or "page"

        ext = ".html"
        if page.is_binary:
            ext = ".bin"
            last = page.final_url.split("?", 1)[0].split("#", 1)[0].rsplit("/", 1)[-1]
            if "." in last:
                candidate = "." + last.rsplit(".", 1)[-1]
                if 1 < len(candidate) <= 6 and all(c.isalnum() for c in candidate[1:]):
                    ext = candidate.lower()

        name = "page_" + safe
        if not safe.lower().endswith(ext):
            name += ext
        path = self.report_builder.folder + "/" + name

        data = page.content
        if page.is_binary:
            with open(path, "wb") as handle:
                handle.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        else:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(data if isinstance(data, str) else data.decode("utf-8", "replace"))
    