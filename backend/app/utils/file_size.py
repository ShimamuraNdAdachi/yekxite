class FileSize:
    """文件大小包装类"""
    UNITS = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}

    def __init__(self, size: int | float, unit: str = "B"):
        # 统一转换为 字节 存储
        unit = unit.upper()
        if unit not in self.UNITS:
            raise ValueError(f"allowed units：{list(self.UNITS.keys())}")

        self.bytes = int(size * self.UNITS[unit])

    # ------------------------------
    # 运算符重载
    # ------------------------------
    def __gt__(self, other):
        """ > 大于 """
        if isinstance(other, FileSize):
            return self.bytes > other.bytes
        return self.bytes > other

    def __lt__(self, other):
        """ < 小于 """
        if isinstance(other, FileSize):
            return self.bytes < other.bytes
        return self.bytes < other

    def __ge__(self, other):
        """ >= 大于等于 """
        if isinstance(other, FileSize):
            return self.bytes >= other.bytes
        return self.bytes >= other

    def __le__(self, other):
        """ <= 小于等于 """
        if isinstance(other, FileSize):
            return self.bytes <= other.bytes
        return self.bytes <= other

    def __eq__(self, other):
        """ == 等于 """
        if isinstance(other, FileSize):
            return self.bytes == other.bytes
        return self.bytes == other

    def __ne__(self, other):
        """ != 不等于 """
        return not self == other

    @property
    def kb(self):
        return self.bytes / self.UNITS["KB"]

    @property
    def mb(self):
        return self.bytes / self.UNITS["MB"]

    @property
    def gb(self):
        return self.bytes / self.UNITS["GB"]

    @property
    def tb(self):
        return self.bytes / self.UNITS["TB"]

    # 格式化输出
    def __str__(self):
        if self.bytes >= self.UNITS["TB"]:
            return f"{self.tb:.2f} TB"
        elif self.bytes >= self.UNITS["GB"]:
            return f"{self.gb:.2f} GB"
        elif self.bytes >= self.UNITS["MB"]:
            return f"{self.mb:.2f} MB"
        elif self.bytes >= self.UNITS["KB"]:
            return f"{self.kb:.2f} KB"
        return f"{self.bytes} B"


if __name__ == '__main__':
    pass
