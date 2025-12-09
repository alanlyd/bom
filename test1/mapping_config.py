from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


# ========== BOM 头部字段（项目 + 产品） ==========

@dataclass(frozen=True)
class HeaderMapping:
    keyword: str          # Excel 单元格中包含的关键字
    target_model: str     # 目标模型名：Project / Product
    target_field: str     # 模型字段名


BOM_HEADER_MAPPINGS: List[HeaderMapping] = [
    HeaderMapping(keyword="用户名称（项目名称）", target_model="Project", target_field="project_name"),
    HeaderMapping(keyword="合同编号（项目号）", target_model="Project", target_field="contract_no"),
    HeaderMapping(keyword="下达生产任务日期", target_model="Project", target_field="created_date"),
    HeaderMapping(keyword="产品名称", target_model="Product", target_field="product_name"),
    HeaderMapping(keyword="规格", target_model="Product", target_field="spec"),
    HeaderMapping(keyword="单位", target_model="Product", target_field="unit"),
    HeaderMapping(keyword="出厂编号", target_model="Product", target_field="factory_serial_no"),
    HeaderMapping(keyword="产品数量", target_model="Product", target_field="quantity"),
]


# ========== BOM 明细表头 ==========

@dataclass(frozen=True)
class ColumnMapping:
    header_text: str      # 表头原文，比如 “序号”
    target_model: str     # 目标模型名：BOMItem
    target_field: str     # 模型字段名


BOM_COLUMN_MAPPINGS: List[ColumnMapping] = [
    ColumnMapping(header_text="序号", target_model="BOMItem", target_field="line_no"),
    ColumnMapping(header_text="物料分组一级", target_model="BOMItem", target_field="group_level1"),
    ColumnMapping(header_text="物料分组二级", target_model="BOMItem", target_field="group_level2"),
    ColumnMapping(header_text="物料分组三级", target_model="BOMItem", target_field="group_level3"),
    ColumnMapping(header_text="物料分组四级", target_model="BOMItem", target_field="group_level4"),
    ColumnMapping(header_text="物料分组五级", target_model="BOMItem", target_field="group_level5"),
    ColumnMapping(header_text="物料分组编码", target_model="BOMItem", target_field="group_code"),
    ColumnMapping(header_text="物料编码（期初BOM导入需进行填写）", target_model="BOMItem", target_field="material_code"),
    ColumnMapping(header_text="名称", target_model="BOMItem", target_field="name"),
    ColumnMapping(header_text="规格", target_model="BOMItem", target_field="spec"),
    ColumnMapping(header_text="单位", target_model="BOMItem", target_field="unit"),
    ColumnMapping(header_text="单位数量", target_model="BOMItem", target_field="quantity"),
    ColumnMapping(header_text="备注说明", target_model="BOMItem", target_field="remark"),
]


# BOM 明细表头所在行的关键字（用它来定位 BOM 表头行）
BOM_HEADER_ROW_KEYWORD: str = "序号"


# ========== 物料主数据列索引（无表头，全靠列位置） ==========

# 对应 “物料_模板字段清单” 中的列索引说明
MATERIAL_GROUP_COLS: Dict[str, int] = {
    "level1_name": 0,   # 原材料
    "level1_code": 1,   # 1.0
    "level2_name": 2,   # 一次元件
    "level2_code": 3,   # 1.01
    "level3_name": 4,   # 电压等级，如 24kV
    "level3_code": 5,   # 1.01.01
}

MATERIAL_COLS: Dict[str, int] = {
    # 物料类目名称
    "category_name": 6,      # 真空断路器
    # 规格有两个位置：第 9 列（索引 8）和第 14 列（索引 13）
    "spec_candidate1": 8,    # 一处规格
    "spec_candidate2": 13,   # 另一处规格
    # 单位
    "unit": 10,
    # 主编码（最终库存编码）
    "material_code": 11,
    # 物料名称
    "name": 12,
    # 备注说明
    "remark": 14,
}

# 默认 Sheet 名（可在调用处覆盖）
MATERIAL_SHEET_NAME: str = "Sheet1"
BOM_SHEET_NAME: str = "Sheet1"


def build_bom_header_keyword_index() -> Dict[str, HeaderMapping]:
    """方便通过 keyword 快速找到映射配置。"""
    return {m.keyword: m for m in BOM_HEADER_MAPPINGS}


def build_bom_column_header_index() -> Dict[str, ColumnMapping]:
    """通过表头文本找到目标字段。"""
    return {m.header_text: m for m in BOM_COLUMN_MAPPINGS}
