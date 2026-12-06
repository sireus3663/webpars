from analyzers.models import Analyzer

CHECKS = (
    ("strict-transport-security", 15),
    ("content-security-policy", 20),
    ("x-frame-options", 10),
    ("x-content-type-options", 10),
    ("referrer-policy", 10),
    ("permissions-policy", 10),
)

COOKIE_MAX = 10


class SecurityAnalyzer(Analyzer):
    name = "security"
    stage = "page"
    requires = ("crawl",)

    def run(self, ctx):
        page = ctx.storage.get(ctx.config.url)
        if page is None and ctx.crawl and ctx.crawl.pages:
            page = next(iter(ctx.crawl.pages.values()))
        header_max = sum(weight for _, weight in CHECKS)
        max_score = header_max + COOKIE_MAX

        if page is None:
            return {
                "score": 0,
                "max_score": max_score,
                "header_score": 0,
                "header_max": header_max,
                "cookie_score": 0,
                "cookie_max": COOKIE_MAX,
                "cookie_count": 0,
                "cookie_checks": [],
                "present": [],
                "missing": [header for header, _ in CHECKS],
                "cookie_issues": [],
                "checks": [
                    {"name": header, "weight": weight, "present": False}
                    for header, weight in CHECKS
                ],
            }

        headers = {key.lower(): value for key, value in page.headers.items()}
        present = []
        missing = []
        checks = []
        header_score = 0

        for header, weight in CHECKS:
            found = header in headers
            if found:
                present.append(header)
                header_score += weight
            else:
                missing.append(header)
            checks.append({"name": header, "weight": weight, "present": found})

        cookie_issues = []
        cookie_checks = []
        cookie_score = 0
        cookie_count = len(page.cookies)

        if page.cookies:
            secure = sum(1 for cookie in page.cookies if cookie.get("secure"))
            httponly = sum(1 for cookie in page.cookies if cookie.get("httponly"))

            secure_ok = secure == cookie_count
            if secure_ok:
                cookie_score += 5
            else:
                cookie_issues.append("не все cookies с флагом Secure")
            cookie_checks.append({"name": "Secure", "points": 5, "ok": secure_ok})

            httponly_ok = httponly == cookie_count
            if httponly_ok:
                cookie_score += 5
            else:
                cookie_issues.append("не все cookies с флагом HttpOnly")
            cookie_checks.append({"name": "HttpOnly", "points": 5, "ok": httponly_ok})

            for cookie in page.cookies:
                if not cookie.get("samesite"):
                    cookie_issues.append(f"{cookie.get('name')}: нет SameSite")

        score = header_score + cookie_score

        return {
            "score": score,
            "max_score": max_score,
            "header_score": header_score,
            "header_max": header_max,
            "cookie_score": cookie_score,
            "cookie_max": COOKIE_MAX,
            "cookie_count": cookie_count,
            "cookie_checks": cookie_checks,
            "present": present,
            "missing": missing,
            "cookie_issues": cookie_issues,
            "checks": checks,
        }

    def save(self, orchestrator):
        data = orchestrator.ctx.results.get("security")
        if not data:
            raise ValueError("нет данных security для сохранения")

        save = {
            "score": int(data.get("score", 0)),
            "max_score": int(data.get("max_score", 0)),
            "header_score": int(data.get("header_score", 0)),
            "header_max": int(data.get("header_max", 0)),
            "cookie_score": int(data.get("cookie_score", 0)),
            "cookie_max": int(data.get("cookie_max", 0)),
            "cookie_count": int(data.get("cookie_count", 0)),
            "cookie_checks": [
                {
                    "name": str(check.get("name", "")),
                    "points": int(check.get("points", 0)),
                    "ok": bool(check.get("ok")),
                }
                for check in (data.get("cookie_checks") or [])
            ],
            "present": [str(item) for item in (data.get("present") or [])],
            "missing": [str(item) for item in (data.get("missing") or [])],
            "cookie_issues": [str(item) for item in (data.get("cookie_issues") or [])],
            "checks": [
                {
                    "name": str(check.get("name", "")),
                    "weight": int(check.get("weight", 0)),
                    "present": bool(check.get("present")),
                }
                for check in (data.get("checks") or [])
            ],
        }

        return orchestrator.report_builder.save("security", save)
