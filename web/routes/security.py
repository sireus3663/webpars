from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from analyzers.modules.security import SecurityAnalyzer

router = APIRouter(prefix="/security")


@router.get("")
def security_page(request: Request):
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    return server.render(
        request,
        "security.html",
        {
            "title": "безопасность",
            "scan": ctx.scans.get("security"),
            "result": ctx.results.get("security"),
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.post("/save")
def security_save(request: Request):
    server = request.app.state.server
    try:
        SecurityAnalyzer().save(server.orchestrator)
    except Exception:
        return RedirectResponse("/security?saved=0", status_code=303)
    return RedirectResponse("/security?saved=1", status_code=303)
