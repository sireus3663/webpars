import sys
sys.dont_write_bytecode = True  # чтобы __pycache__ не создавался

from terminal.init import Terminal
from storage import Storage
from analyzers.init import Orchestrator
from web.init import Server
from logger import Logger



def main():
    config = Terminal().run()
    config.logger = logger
    logger.log("старт: параметры конфигурации:\n" + str(config))
    storage = Storage(config)

    if not storage.ping():
        logger.log(f"сайт недоступен: {config.url}")
        print(f"Сайт недоступен: {config.url}")
        return
    logger.log("ping: сайт доступен")
    logger.print_log = True
    orchestrator = Orchestrator(config, storage)

    crawl = orchestrator.run()
    if crawl is None:
        logger.log("обход не выполнен")
        return

    #запуск сервера
    logger.print_log = False
    server = Server(orchestrator)
    server.start()
    return()
    
    
logger = Logger()
try:
    main()
except BaseException as exc:
    logger.log(f"{type(exc).__name__}: {exc}")
    logger.save_logs()
input("нажите клавишу для закрытия программы ")
    

