from terminal.init import BoolSetting


class ActiveScan(BoolSetting):
    key = "active"
    label = "Активные сканеры (dirbrute/gitdump/portscan)"
    default = False
