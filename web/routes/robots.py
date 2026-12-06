from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from analyzers.modules.robots import RobotsAnalyzer

router = APIRouter(prefix="/robots")


@router.get("")
def robots_page(request: Request):
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    return server.render(
        request,
        "robots.html",
        {
            "title": "robots.txt",
            "scan": ctx.scans.get("robots"),
            "result": ctx.results.get("robots"),
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.post("/save")
def robots_save(request: Request):
    server = request.app.state.server
    try:
        RobotsAnalyzer().save(server.orchestrator)
    except Exception:
        return RedirectResponse("/robots?saved=0", status_code=303)
    return RedirectResponse("/robots?saved=1", status_code=303)
