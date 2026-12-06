from analyzers.models import Analyzer


class FetchAnalyzer(Analyzer):
    name = "fetch"
    stage = "page"

    def run(self, ctx):
        page = ctx.storage.get(ctx.config.url)
        if page is None:
            page = ctx.storage.fetch(ctx.config.url)
        if page is None:
            return {}
        return {
            "url": page.url,
            "status": page.status,
            "final_url": page.final_url,
            "redirect_chain": page.redirect_chain,
            "headers": page.headers,
            "cookies": page.cookies,
            "elapsed_ms": page.elapsed_ms,
            "size": page.size,
        }
    def save(self, orchestrator):
        data = orchestrator.ctx.results.get("fetch")
        if not data:
            raise ValueError("нет данных фетча для сохранения")

        save = {
            "url": data.get("url", ""),
            "status": data.get("status", 0),
            "final_url": data.get("final_url", ""),
            "redirect_chain": [
                str(item) for item in (data.get("redirect_chain") or [])
            ],
            "headers": {
                str(name): str(value)
                for name, value in (data.get("headers") or {}).items()
            },
            "cookies": [
                {
                    "name": str(cookie.get("name", "")),
                    "value": str(cookie.get("value", "")),
                    "secure": bool(cookie.get("secure")),
                    "httponly": bool(cookie.get("httponly")),
                    "samesite": str(cookie.get("samesite") or ""),
                    "domain": str(cookie.get("domain") or ""),
                    "path": str(cookie.get("path") or ""),
                }
                for cookie in (data.get("cookies") or [])
            ],
            "elapsed_ms": data.get("elapsed_ms", 0),
            "size": data.get("size", 0),
        }

        return orchestrator.report_builder.save("fetch", save)