from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
import uvicorn
import socket

from web.routes import controls, crawler, fetch, robots, security

NAV = {
    "fetch": {"label": "базовые данные", "url": "/fetch"},
    "robots": {"label": "robots.txt", "url": "/robots"},
    "security": {"label": "безопасность", "url": "/security"},
}


class Server:
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator
        self.port = self.find_free_port()
        self.app = FastAPI()
        self.templates = Jinja2Templates(directory="web/templates")
        self.app.state.server = self
        
        self.include_routers()
        
    def find_free_port(self):
        host = "127.0.0.1"
        start_port = 8000
        for port in range(start_port, start_port + 50):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                try:
                    sock.bind((host, port))
                except OSError:
                    continue
                return port
        raise RuntimeError(f"не удалось найти свободный порт")
    
    def include_routers(self):
        self.app.include_router(controls.router)
        self.app.include_router(crawler.router)
        self.app.include_router(fetch.router)
        self.app.include_router(robots.router)
        self.app.include_router(security.router)

    def nav_items(self): #пункты меню для завершённых сканов
        items = []
        scans = self.orchestrator.ctx.scans
        for name, meta in NAV.items():
            record = scans.get(name)
            if record is not None and record.status == "done":
                items.append(meta)
        return items

    def render(self, request, name, context=None): #общий рендер с состоянием сканов
        context = dict(context or {})
        context.setdefault("scans", self.orchestrator.ctx.scans)
        context.setdefault("nav_items", self.nav_items())
        return self.templates.TemplateResponse(
            request=request,
            name=name,
            context=context,
        )

    def start(self):
        logger = self.orchestrator.config.logger
        message = f"сервер запущен на {self.get_adres()}"
        if logger is not None:
            logger.log(message)
        print(message)
        try:
            uvicorn.run(self.app, host="127.0.0.1", port=self.port)
        finally:
            if logger is not None:
                logger.log("сервер остановлен")
            print("сервер остановлен")
        
    def get_adres(self):
        return f"http://127.0.0.1:{self.port}/"