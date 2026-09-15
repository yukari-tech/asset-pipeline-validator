"""
アセット命名規則・検証ルールの定義。
Qt(PySide6)には依存しない、純粋なルール定義のみを置くモジュール。
"""

from dataclasses import dataclass

TEXTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tga", ".tiff"}
MODEL_EXTENSIONS = {".fbx", ".obj", ".blend", ".ma", ".mb"}

MAX_TEXTURE_SIZE = 2048  # px(片辺の上限)


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    expected_prefix: str


CATEGORY_TEXTURE = Category(key="texture", label="テクスチャ", expected_prefix="T_")
CATEGORY_MODEL = Category(key="model", label="モデル", expected_prefix="SM_")
CATEGORY_OTHER = Category(key="other", label="その他", expected_prefix="")


def detect_category(filename: str) -> Category:
    ext = _extension(filename)
    if ext in TEXTURE_EXTENSIONS:
        return CATEGORY_TEXTURE
    if ext in MODEL_EXTENSIONS:
        return CATEGORY_MODEL
    return CATEGORY_OTHER


def _extension(filename: str) -> str:
    dot = filename.rfind(".")
    return filename[dot:].lower() if dot != -1 else ""


def is_power_of_two(value: int) -> bool:
    return value > 0 and (value & (value - 1)) == 0


def suggest_name(filename: str, category: Category) -> str | None:
    """命名規則違反のファイルに、修正案のファイル名を提案する。既に規則通りならNone。"""
    if not category.expected_prefix:
        return None
    if filename.startswith(category.expected_prefix):
        return None

    dot = filename.rfind(".")
    stem, ext = (filename[:dot], filename[dot:]) if dot != -1 else (filename, "")
    normalized_stem = stem.replace(" ", "_").replace("-", "_")
    return f"{category.expected_prefix}{normalized_stem}{ext}"
