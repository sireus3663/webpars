import sys
sys.dont_write_bytecode = True  # чтобы __pycache__ не создавался

from terminal.init import Terminal
from storage import Storage
from analyzers.init import Orchestrator
from web.init import Server



def main():
    config = Terminal().run()
    storage = Storage(config)

    if not storage.ping():
        print(f"Сайт недоступен: {config.url}")
        return

    orchestrator = Orchestrator(config, storage)

    if orchestrator.run() is None:
        print("Не удалось выполнить обход.")
        return

    #запуск сервера
    try:
        server = Server(orchestrator)
    except Exception as exc:
        print(str(exc))
        return
    server.start()
    return()
    

main()

