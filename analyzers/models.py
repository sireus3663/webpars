import threading
import time


class Analyzer: #шаблон анализёра
    name = ""
    stage = "page"
    requires = ()
    default_enabled = True

    def __init__(self, params=None):
        self.params = params or {}

    def run(self, ctx):
        raise NotImplementedError


class Config: #параметры анализа
    def __init__(self):
        self.url = ""
        self.max_pages = 50
        self.max_depth = 2
        self.delay = 500
        self.timeout = 10
        self.respect_robots = True
        self.active = False
        self.subdomains = False
        self.out_dir = "reports"
        self.user_agent = "webpars"
        self.analyzers = {}
        self.logger = None

    def __str__(self):
        robots = "да" if self.respect_robots else "нет"
        active = "да" if self.active else "нет"
        subs = "да" if self.subdomains else "нет"
        return (
            f"URL: {self.url}\n"
            f"Максимум страниц: {self.max_pages}\n"
            f"Максимум глубины: {self.max_depth}\n"
            f"Пауза между запросами, мс: {self.delay}\n"
            f"Таймаут запроса, сек: {self.timeout}\n"
            f"Уважать robots.txt: {robots}\n"
            f"Активные сканеры: {active}\n"
            f"Поддомены: {subs}"
        )


class Page: #скан страницы
    def __init__(self, url, status=0, final_url="", headers=None, cookies=None,
                 content="", is_binary=False, size=0, elapsed_ms=0, depth=0,
                 redirect_chain=None):
        self.url = url
        self.status = status
        self.final_url = final_url or url
        self.headers = headers or {}
        self.cookies = cookies or []
        self.content = content
        self.is_binary = is_binary
        self.size = size
        self.elapsed_ms = elapsed_ms
        self.depth = depth
        self.redirect_chain = redirect_chain or []
        # self.tls = tls

    @property
    def content_type(self):
        for key, value in self.headers.items():
            if key.lower() == "content-type":
                return value
        return ""


class CrawlResult: #результат обхода
    def __init__(self):
        self.pages = {}
        self.assets = set()
        self.graph = {}
        self.broken = []
    def __str__(self):
        return (
            f"pages {self.pages} ------------------------------\n"
            f"assets {self.assets} ------------------------------------\n"
            f"graph {self.graph} ---------------------------------\n"
            f"broken {self.broken} -----------------------------------\n" 
        )


class SiteReport: #шаблон для создание репорта
    def __init__(self, target):
        self.target = target
        self.started_at = None
        self.duration_s = 0.0
        self.results = {}
        self.errors = {}
        self.skipped = {}
        self.artifacts = {}


class ScanRecord: #состояние одного скана
    def __init__(self):
        self.status = "idle"   # idle | running | done | failed
        self.started_at = None
        self.finished_at = None
        self.duration_s = None
        self.error = None


class Context: #контекст анализа: входные данные и общие результаты для анализаторов
    def __init__(self, config, storage):
        self.config = config
        self.storage = storage
        self.crawl = None
        self.results = {}
        self.scans = {}          # имя анализатора -> ScanRecord
        self._scan_lock = threading.Lock()

    def begin_scan(self, name): #начать скан; False если уже идёт или завершён
        with self._scan_lock:
            record = self.scans.get(name)
            if record is not None and record.status in ("running", "done"):
                return False
            if record is None:
                record = ScanRecord()
                self.scans[name] = record
            record.status = "running"
            record.started_at = time.time()
            record.finished_at = None
            record.duration_s = None
            record.error = None
            return True

    def finish_scan(self, name, result=None, error=None): #завершить скан
        with self._scan_lock:
            record = self.scans.get(name)
            if record is None:
                record = ScanRecord()
                self.scans[name] = record
            record.finished_at = time.time()
            if record.started_at is not None:
                record.duration_s = round(record.finished_at - record.started_at, 2)
            if error is not None:
                record.status = "failed"
                record.error = str(error)
            else:
                record.status = "done"
                record.error = None
                if result is not None:
                    self.results[name] = result

    def scan_status(self, name): #status: idle | running | done | failed
        record = self.scans.get(name)
        if record is None:
            return "idle"
        return record.status
