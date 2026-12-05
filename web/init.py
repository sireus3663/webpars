from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
import uvicorn
import socket

from web.routes import controls, crawler

    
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

        
    def start(self):
        print(f"сервер запущен на {self.get_adres()}")
        try:
            uvicorn.run(self.app, host="127.0.0.1", port=self.port)
        finally:
            print("сервер остановлен")
        
    def get_adres(self):
        return f"http://127.0.0.1:{self.port}/"