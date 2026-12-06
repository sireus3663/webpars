from urllib.parse import urljoin

from analyzers.models import Analyzer


class RobotsAnalyzer(Analyzer):
    name = "robots"
    stage = "page"

    def run(self, ctx):
        storage = ctx.storage
        urls = storage.sitemap_urls()
        text = storage.robots_text or ""
        return {
            "robots_url": urljoin(storage.base_url, "/robots.txt"),
            "robots_found": bool(text),
            "robots_length": len(text),
            "sitemap_urls": urls,
            "robots_text": text,
        }

    def save(self, orchestrator):
        data = orchestrator.ctx.results.get("robots")
        if not data:
            raise ValueError("нет данных robots для сохранения")

        save = {
            "robots_url": data.get("robots_url", ""),
            "robots_found": bool(data.get("robots_found")),
            "robots_length": data.get("robots_length", 0),
            "sitemap_urls": [
                str(url) for url in (data.get("sitemap_urls") or [])
            ],
            "robots_text": str(data.get("robots_text", "")),
        }

        return orchestrator.report_builder.save("robots", save)
