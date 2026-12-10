from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from analyzers.modules.fetch import FetchAnalyzer
from analyzers.modules.robots import RobotsAnalyzer
from analyzers.modules.security import SecurityAnalyzer

router = APIRouter()

SCAN_MESSAGES = {
    "done": "Скан выполнен.",
    "busy": "Этот скан уже запущен или выполнен.",
    "failed": "Скан завершился с ошибкой.",
}


def log_scan(ctx, message):
    logger = ctx.config.logger
    logger.log(message)


@router.get("/")
def controls(request: Request): #контролс - это хом страница
    server = request.app.state.server
    message = SCAN_MESSAGES.get(request.query_params.get("scan", ""), "")
    return server.render(
        request,
        "control.html",
        {
            "title": "Мой сайт",
            "username": "Разработчик",
            "message": message,
        },
    )


@router.post("/fetch_scan")
def fetch_scan(request: Request): #запуск фетча
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    name = FetchAnalyzer.name

    if not ctx.begin_scan(name):
        log_scan(ctx, "scan fetch: пропуск (уже идёт или выполнен)")
        return RedirectResponse("/?scan=busy", status_code=303)

    log_scan(ctx, "scan fetch: старт")
    try:
        result = FetchAnalyzer().run(ctx)
    except Exception as exc:
        ctx.finish_scan(name, error=f"{type(exc).__name__}: {exc}")
        log_scan(ctx, f"scan fetch: ошибка {type(exc).__name__}: {exc}")
        return RedirectResponse("/?scan=failed", status_code=303)

    if not result:
        ctx.finish_scan(name, error="не удалось получить данные")
        log_scan(ctx, "scan fetch: нет данных")
        return RedirectResponse("/?scan=failed", status_code=303)

    ctx.finish_scan(name, result=result)
    log_scan(ctx, "scan fetch: готово")
    return RedirectResponse("/?scan=done", status_code=303)


@router.post("/robots_scan")
def robots_scan(request: Request): #запуск скана robots.txt
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    name = RobotsAnalyzer.name

    if not ctx.begin_scan(name):
        log_scan(ctx, "scan robots: пропуск (уже идёт или выполнен)")
        return RedirectResponse("/?scan=busy", status_code=303)

    log_scan(ctx, "scan robots: старт")
    try:
        result = RobotsAnalyzer().run(ctx)
    except Exception as exc:
        ctx.finish_scan(name, error=f"{type(exc).__name__}: {exc}")
        log_scan(ctx, f"scan robots: ошибка {type(exc).__name__}: {exc}")
        return RedirectResponse("/?scan=failed", status_code=303)

    if not result:
        ctx.finish_scan(name, error="не удалось получить данные")
        log_scan(ctx, "scan robots: нет данных")
        return RedirectResponse("/?scan=failed", status_code=303)

    ctx.finish_scan(name, result=result)
    log_scan(ctx, "scan robots: готово")
    return RedirectResponse("/?scan=done", status_code=303)


@router.post("/security_scan")
def security_scan(request: Request): #запуск скана безопасности
    server = request.app.state.server
    ctx = server.orchestrator.ctx
    name = SecurityAnalyzer.name

    if not ctx.begin_scan(name):
        log_scan(ctx, "scan security: пропуск (уже идёт или выполнен)")
        return RedirectResponse("/?scan=busy", status_code=303)

    log_scan(ctx, "scan security: старт")
    try:
        result = SecurityAnalyzer().run(ctx)
    except Exception as exc:
        ctx.finish_scan(name, error=f"{type(exc).__name__}: {exc}")
        log_scan(ctx, f"scan security: ошибка {type(exc).__name__}: {exc}")
        return RedirectResponse("/?scan=failed", status_code=303)

    if not result:
        ctx.finish_scan(name, error="не удалось получить данные")
        log_scan(ctx, "scan security: нет данных")
        return RedirectResponse("/?scan=failed", status_code=303)

    ctx.finish_scan(name, result=result)
    log_scan(ctx, "scan security: готово")
    return RedirectResponse("/?scan=done", status_code=303)
