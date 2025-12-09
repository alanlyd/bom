from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Optional
import math

class Severity(str, Enum):
    ERROR = "Error"
    WARNING = "Warning"


@dataclass
class ValidationError:
    """导入过程中的单条错误信息"""
    model: str
    field: str
    message: str
    severity: Severity = Severity.ERROR
    row_index: Optional[int] = None  # 0-based 行号（不含表头）
    sheet: Optional[str] = None      # Sheet 名称
    value: Any = None                # 发生错误时的原始值

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "field": self.field,
            "message": self.message,
            "severity": self.severity.value,
            "row_index": self.row_index,
            "sheet": self.sheet,
            "value": self.value,
        }


@dataclass
class Project:
    project_name: str
    contract_no: str
    # 允许为空，留给校验阶段报错
    created_date: Optional[date] = None


@dataclass
class Product:
    product_name: str
    spec: str
    unit: str
    factory_serial_no: str
    quantity: Decimal


@dataclass
class MaterialGroup:
    level1_name: str
    level1_code: str
    level2_name: str
    level2_code: str
    level3_name: str
    level3_code: str
    level4_name: str = "补位（默认）"
    level4_code: str = ""
    level5_name: str = "补位（默认）"
    level5_code: str = ""
    group_code: str = ""  # 完整分组编码，如 1.01.01

    def key(self) -> str:
        """唯一键，用于去重。优先使用 group_code。"""
        return self.group_code or f"{self.level1_code}.{self.level2_code}.{self.level3_code}"


@dataclass
class Material:
    material_code: str                # 主编码，与 BOM 对接
    name: str                         # 物料名称
    spec: str                         # 物料规格
    unit: str                         # 计量单位
    remark: Optional[str]
    group_code: str                   # 物料分组编码
    category_name: str                # 物料类目名称


@dataclass
class BOMItem:
    line_no: int
    group_level1: str
    group_level2: str
    group_level3: str
    group_level4: str
    group_level5: str
    group_code: str
    material_code: str
    name: str
    spec: str
    unit: str
    quantity: Decimal
    remark: Optional[str] = None


@dataclass
class ImportContext:
    """导入校验上下文：单位字典、已存在物料编码等"""
    valid_units: Optional[List[str]] = None
    # 物料主数据中已经存在的编码（例如来自数据库），用于 BOMItem.material_code Exists 校验
    existing_material_codes: Optional[List[str]] = None


@dataclass
class MaterialImportResult:
    materials: List[Material] = field(default_factory=list)
    material_groups: List[MaterialGroup] = field(default_factory=list)
    errors: List[ValidationError] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "materials": [asdict(m) for m in self.materials],
            "material_groups": [asdict(g) for g in self.material_groups],
            "errors": [e.to_dict() for e in self.errors],
        }


@dataclass
class BOMImportResult:
    project: Optional[Project]
    product: Optional[Product]
    bom_items: List[BOMItem] = field(default_factory=list)
    errors: List[ValidationError] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project": asdict(self.project) if self.project else None,
            "product": asdict(self.product) if self.product else None,
            "bom_items": [asdict(b) for b in self.bom_items],
            "errors": [e.to_dict() for e in self.errors],
        }


# ========== 通用解析工具函数 ==========

def parse_decimal(value: Any) -> Optional[Decimal]:
    """安全的 Decimal 解析：
    - 空值 / NaN / Infinity 统一返回 None
    - 仅返回有限数值
    """
    if value is None:
        return None

    # 已经是 Decimal 的情况，过滤掉 NaN / Infinity
    if isinstance(value, Decimal):
        if value.is_nan() or not value.is_finite():
            return None
        return value

    # float / int
    if isinstance(value, (int, float)):
        # float 的 NaN
        if isinstance(value, float) and (math.isnan(value)):
            return None
        return Decimal(str(value))

    # 字符串
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            d = Decimal(s)
            if d.is_nan() or not d.is_finite():
                return None
            return d
        except InvalidOperation:
            return None

    return None


def parse_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        # pandas 读出来的 1.0 -> 1
        if value != value:  # NaN
            return None
        return int(value)
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            return int(float(s))
        except ValueError:
            return None
    return None


def parse_date(value: Any) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
    return None
