import json
import os
from datetime import datetime

class Logger:
    def __init__(self):
        self.journal = []
        self.print_log = False

    def make_folder(self):
        os.makedirs("logs", exist_ok=True)
        date = datetime.now().strftime("%Y-%m-%d")
        folder = os.path.join("logs", date)
        os.makedirs(folder, exist_ok=True)
        return folder
    def save_logs(self):
        path = os.path.join(self.make_folder(), f"log.txt")
        with open(path, "w", encoding="utf-8") as f:
            for item in self.journal:
                f.write(f"{item}\n")
        return path
    def log(self, data:str):
        if len(self.journal) > 200: #чтобы не было утечки памяти; храним последние записи
            self.journal = self.journal[-200:]
        self.journal.append(data)
        if self.print_log:
            print(data)