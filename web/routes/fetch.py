from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from analyzers.modules.fetch import FetchAnalyzer

router = APIRouter(prefix="/fetch")


@router.get("")
def fetch_page(request: Request):
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    return server.render(
        request,
        "fetch.html",
        {
            "title": "базовые данные",
            "username": "фетч",
            "scan": ctx.scans.get("fetch"),
            "result": ctx.results.get("fetch"),
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.post("/save")
def fetch_save(request: Request):
    server = request.app.state.server
    try:
        FetchAnalyzer().save(server.orchestrator)
    except Exception:
        return RedirectResponse("/fetch?saved=0", status_code=303)
    return RedirectResponse("/fetch?saved=1", status_code=303)
