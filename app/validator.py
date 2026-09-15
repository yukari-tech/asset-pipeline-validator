"""
フォルダ内のアセットファイルをスキャンし、命名規則・テクスチャサイズを検証する。
Qtには依存しない、純粋なロジックのみを置くモジュール(GUIからもCLIからも呼べる)。
"""

import os
from dataclasses import dataclass, field
from enum import Enum

from PIL import Image, UnidentifiedImageError

from app.rules import (
    MAX_TEXTURE_SIZE,
    CATEGORY_TEXTURE,
    detect_category,
    is_power_of_two,
    suggest_name,
)


class Status(Enum):
    OK = "OK"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass
class AssetResult:
    path: str
    filename: str
    category_label: str
    status: Status
    issues: list[str] = field(default_factory=list)
    suggested_name: str | None = None


def _validate_texture_dimensions(path: str, issues: list[str]) -> Status:
    try:
        with Image.open(path) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError):
        issues.append("画像として読み込めませんでした")
        return Status.ERROR

    status = Status.OK
    if width > MAX_TEXTURE_SIZE or height > MAX_TEXTURE_SIZE:
        issues.append(f"サイズが上限({MAX_TEXTURE_SIZE}px)を超えています({width}x{height})")
        status = Status.ERROR
    if not (is_power_of_two(width) and is_power_of_two(height)):
        issues.append(f"2のべき乗サイズではありません({width}x{height})")
        if status is not Status.ERROR:
            status = Status.WARNING
    return status


def validate_file(path: str) -> AssetResult:
    filename = os.path.basename(path)
    category = detect_category(filename)
    issues: list[str] = []
    status = Status.OK

    suggested = suggest_name(filename, category)
    if suggested is not None:
        issues.append(f"命名規則違反(想定プレフィックス: {category.expected_prefix})")
        status = Status.ERROR

    if category is CATEGORY_TEXTURE:
        size_status = _validate_texture_dimensions(path, issues)
        if size_status is Status.ERROR:
            status = Status.ERROR
        elif size_status is Status.WARNING and status is not Status.ERROR:
            status = Status.WARNING

    return AssetResult(
        path=path,
        filename=filename,
        category_label=category.label,
        status=status,
        issues=issues,
        suggested_name=suggested,
    )


def scan_directory(directory: str) -> list[AssetResult]:
    results = []
    for root, _dirs, files in os.walk(directory):
        for filename in sorted(files):
            if filename.startswith("."):
                continue
            results.append(validate_file(os.path.join(root, filename)))
    return results
