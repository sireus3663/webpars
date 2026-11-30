import json
import os
from datetime import datetime


class ReportBuilder:
    def __init__(self, config, root=None):
        self.config = config
        self.root = root or getattr(config, "out_dir", "reports")

    def make_folder(self):
        base = os.path.join(self.root, self.domain())
        os.makedirs(base, exist_ok=True)
        date = datetime.now().strftime("%Y-%m-%d")
        folder = os.path.join(base, date)
        counter = 2
        while os.path.exists(folder):
            folder = os.path.join(base, f"{date}_{counter}")
            counter += 1
        os.makedirs(folder, exist_ok=True)
        return folder

    def write(self, data, folder=None):
        if folder is None:
            folder = self.make_folder()
        path = os.path.join(folder, "report.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        return path

    def domain(self):
        raw = self.config.url.split("://", 1)[-1].split("/", 1)[0]
        domain = "".join(
            char if char.isalnum() or char in "_.-" else "_"
            for char in raw
        )
        return domain or "site"
