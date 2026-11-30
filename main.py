import sys
sys.dont_write_bytecode = True #чтобы пайкесш не создавался пока

from terminal.init import Terminal
from storage import Storage
from analyzers.init import Orchestrator


while True:
    config = Terminal().run()
    storage = Storage(config)

    if not storage.ping():
        print(f"Сайт недоступен: {config.url}")
        continue

    print(config)
    mrOrchestrator = Orchestrator(config, storage)
    report = mrOrchestrator.run()
    print(report)
    mrOrchestrator.export_crawler(report)
    
    temp = input("репорт должен был создаться")
    break
