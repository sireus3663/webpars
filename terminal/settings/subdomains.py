from terminal.init import BoolSetting


class Subdomains(BoolSetting):
    key = "subdomains"
    label = "Поиск поддоменов"
    default = False
