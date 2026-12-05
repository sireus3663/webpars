import time
from datetime import datetime

from analyzers.models import Analyzer, Context, SiteReport
from analyzers.crawler import Crawler


class Orchestrator:
    def __init__(self, config, storage):
        self.config = config
        self.storage = storage
        self.ctx = Context(config, self.storage)
        #self.report = None

    def run(self):
        #report = SiteReport(self.config.url)
        #self.report = report
        started = time.time()
        #report.started_at = datetime.fromtimestamp(started).isoformat(timespec="seconds")

        root = self.storage.fetch(self.config.url, depth=0)
        if root is None:
            #report.errors["fetch"] = "не удалось загрузить корневую страницу"
            #report.duration_s = round(time.time() - started, 2)
            return None

        try:
            self.ctx.crawl = Crawler(self.storage, self.config).run()
        except Exception as exc:
            self.ctx.crawl = None
            #report.errors["crawl"] = f"{type(exc).__name__}: {exc}"
        return self.ctx.crawl

    def save_crawl(self):
        from report.builder import ReportBuilder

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
        ReportBuilder(self.config).save("crawl", data)
        return True
    