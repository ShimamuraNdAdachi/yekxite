from enum import StrEnum


class TagRelationType(StrEnum):
    ALIAS = "alias"  # 同义名称
    TRANSLATION = "translation"  # 翻译
    ABBREVIATION = "abbreviation"  # 缩写
    RELATED = "related"  # 缩写
    MISSPELLING = "misspelling"  # 错拼
