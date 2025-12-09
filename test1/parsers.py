from __future__ import annotations

from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from collections import OrderedDict

import pandas as pd

from .models import (
    Material,
    MaterialGroup,
    Project,
    Product,
    BOMItem,
    ValidationError,
    Severity,
    MaterialImportResult,
    BOMImportResult,
    parse_decimal,
    parse_int,
    parse_date,
)
from .mapping_config import (
    MATERIAL_GROUP_COLS,
    MATERIAL_COLS,
    MATERIAL_SHEET_NAME,
    BOM_SHEET_NAME,
    BOM_HEADER_ROW_KEYWORD,
    BOM_HEADER_MAPPINGS,
    build_bom_column_header_index,
)


def _safe_str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and pd.isna(v):
        return ""
    return str(v).strip()


# ========== 物料主数据解析 ==========

def parse_material_excel(
    file_path: str,
    sheet_name: str = MATERIAL_SHEET_NAME,
) -> MaterialImportResult:
    errors: list[ValidationError] = []

    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name, header=None)
    except Exception as e:
        errors.append(
            ValidationError(
                model="Material",
                field="*",
                message=f"读取物料表失败: {e}",
                severity=Severity.ERROR,
                sheet=sheet_name,
            )
        )
        return MaterialImportResult(errors=errors)

    # 分组 & 类目列做前向填充
    group_cols_idx = sorted(
        set(MATERIAL_GROUP_COLS.values())
        | {MATERIAL_COLS["category_name"]}
    )
    group_cols_idx = [i for i in group_cols_idx if i < df.shape[1]]
    if group_cols_idx:
        df[group_cols_idx] = df[group_cols_idx].ffill()

    # 用 OrderedDict 保证顺序，又能按编码去重
    materials_by_code: "OrderedDict[str, Material]" = OrderedDict()
    group_dict: dict[str, MaterialGroup] = {}

    n_rows = df.shape[0]
    for row_idx in range(n_rows):
        row = df.iloc[row_idx]

        code_col = MATERIAL_COLS["material_code"]
        if code_col >= len(row):
            continue

        raw_code = row.iloc[code_col]
        if pd.isna(raw_code) or _safe_str(raw_code) == "":
            # 主编码为空的行直接跳过
            continue

        material_code = _safe_str(raw_code)

        def _get(col_idx: int) -> str:
            if col_idx >= len(row):
                return ""
            return _safe_str(row.iloc[col_idx])

        # 物料分组
        mg = MaterialGroup(
            level1_name=_get(MATERIAL_GROUP_COLS["level1_name"]),
            level1_code=_get(MATERIAL_GROUP_COLS["level1_code"]),
            level2_name=_get(MATERIAL_GROUP_COLS["level2_name"]),
            level2_code=_get(MATERIAL_GROUP_COLS["level2_code"]),
            level3_name=_get(MATERIAL_GROUP_COLS["level3_name"]),
            level3_code=_get(MATERIAL_GROUP_COLS["level3_code"]),
        )
        mg.group_code = mg.level3_code
        if mg.group_code and mg.group_code not in group_dict:
            group_dict[mg.group_code] = mg

        # 规格：优先使用右边那列，没有再用左边；不再报“不一致”错误
        spec1 = _get(MATERIAL_COLS["spec_candidate1"])
        spec2 = _get(MATERIAL_COLS["spec_candidate2"])
        spec = spec2 or spec1

        # 名称：为空时自动补
        name = _get(MATERIAL_COLS["name"])
        if not name:
            name = spec or _get(MATERIAL_COLS["category_name"]) or "未命名物料"

        remark = _get(MATERIAL_COLS["remark"]) or None
        category_name = _get(MATERIAL_COLS["category_name"])
        unit = _get(MATERIAL_COLS["unit"])

        if material_code not in materials_by_code:
            # 首次出现该编码 → 创建 Material
            m = Material(
                material_code=material_code,
                name=name,
                spec=spec,
                unit=unit,
                remark=remark,
                group_code=mg.group_code,
                category_name=category_name,
            )
            materials_by_code[material_code] = m
        else:
            # 重复编码 → 合并为一条记录
            existing = materials_by_code[material_code]

            # 若名称/规格完全一样，视为重复行，不报错，只尝试合并备注
            if (existing.name != name) or (existing.spec != spec):
                errors.append(
                    ValidationError(
                        model="Material",
                        field="material_code",
                        message=f"物料编码 {material_code} 在物料表中出现多行，名称/规格不一致，已合并为一条记录（以首行为准）",
                        severity=Severity.WARNING,
                        row_index=row_idx,
                        value={
                            "existing": {"name": existing.name, "spec": existing.spec},
                            "new": {"name": name, "spec": spec},
                        },
                        sheet=sheet_name,
                    )
                )

            # 合并备注
            if remark:
                if existing.remark:
                    if remark not in existing.remark:
                        existing.remark += f"；{remark}"
                else:
                    existing.remark = remark

            # 其他字段（如 unit / category_name），一般以首行为准，如想更复杂可以再设计合并策略

    return MaterialImportResult(
        materials=list(materials_by_code.values()),
        material_groups=list(group_dict.values()),
        errors=errors,
    )


# ========== BOM 解析 ==========

def _find_bom_header_row(df: pd.DataFrame) -> Optional[int]:
    """找到包含“序号”的 BOM 明细表头行"""
    for row_idx in range(df.shape[0]):
        row = df.iloc[row_idx]
        for v in row:
            if isinstance(v, str) and BOM_HEADER_ROW_KEYWORD in v:
                return row_idx
    return None


def _find_right_neighbor(
    df: pd.DataFrame,
    keyword: str,
    max_row: int,
) -> Optional[Tuple[object, int, int]]:
    """
    在 0 ~ max_row-1 行范围里，查找包含 keyword 的单元格，
    返回其右侧单元格的值及位置 (value, row_index, col_index)。
    """
    n_rows, n_cols = df.shape
    search_rows = min(max_row, n_rows)
    for r in range(search_rows):
        for c in range(n_cols - 1):
            v = df.iat[r, c]
            if isinstance(v, str) and keyword in v:
                return df.iat[r, c + 1], r, c + 1
    return None


def parse_bom_excel(
    file_path: str,
    sheet_name: str = BOM_SHEET_NAME,
) -> BOMImportResult:
    errors: List[ValidationError] = []

    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name, header=None)
    except Exception as e:
        errors.append(
            ValidationError(
                model="BOMItem",
                field="*",
                message=f"读取 BOM 文件失败: {e}",
                severity=Severity.ERROR,
                sheet=sheet_name,
            )
        )
        return BOMImportResult(project=None, product=None, errors=errors)

    n_rows = df.shape[0]
    if n_rows == 0:
        errors.append(
            ValidationError(
                model="BOMItem",
                field="*",
                message="BOM Sheet 为空",
                severity=Severity.ERROR,
                sheet=sheet_name,
            )
        )
        return BOMImportResult(project=None, product=None, errors=errors)

    # 先定位 BOM 明细表头行
    bom_header_row = _find_bom_header_row(df)
    if bom_header_row is None:
        errors.append(
            ValidationError(
                model="BOMItem",
                field="*",
                message=f"未在 BOM 中找到包含“{BOM_HEADER_ROW_KEYWORD}”的表头行",
                severity=Severity.ERROR,
                sheet=sheet_name,
            )
        )
        return BOMImportResult(project=None, product=None, errors=errors)

    # 解析 Project / Product 头信息
    project_data: Dict[str, object] = {}
    product_data: Dict[str, object] = {}

    for m in BOM_HEADER_MAPPINGS:
        found = _find_right_neighbor(df, m.keyword, max_row=bom_header_row)
        if not found:
            errors.append(
                ValidationError(
                    model=m.target_model,
                    field=m.target_field,
                    message=f"在 BOM 头部未找到关键字“{m.keyword}”",
                    severity=Severity.ERROR,
                    sheet=sheet_name,
                )
            )
            continue

        raw_value, r, c = found
        if m.target_model == "Project" and m.target_field == "created_date":
            value = parse_date(raw_value)
        elif m.target_model == "Product" and m.target_field == "quantity":
            value = parse_decimal(raw_value)
        else:
            value = _safe_str(raw_value)

        if m.target_model == "Project":
            project_data[m.target_field] = value
        else:
            product_data[m.target_field] = value

    project = Project(
        project_name=str(project_data.get("project_name", "") or ""),
        contract_no=str(project_data.get("contract_no", "") or ""),
        created_date=project_data.get("created_date"),
    )

    product_quantity = product_data.get("quantity")
    if not isinstance(product_quantity, Decimal) or product_quantity is None:
        product_quantity = Decimal("0")

    product = Product(
        product_name=str(product_data.get("product_name", "") or ""),
        spec=str(product_data.get("spec", "") or ""),
        unit=str(product_data.get("unit", "") or ""),
        factory_serial_no=str(product_data.get("factory_serial_no", "") or ""),
        quantity=product_quantity,
    )

    # 解析 BOM 明细
    header_row = df.iloc[bom_header_row]
    header_index = build_bom_column_header_index()
    col_index_by_field: Dict[str, int] = {}

    for col_idx, cell in enumerate(header_row):
        if isinstance(cell, str):
            text = cell.strip()
            mapping = header_index.get(text)
            if mapping:
                col_index_by_field[mapping.target_field] = col_idx

    bom_items: List[BOMItem] = []

    for row_idx in range(bom_header_row + 1, n_rows):
        row = df.iloc[row_idx]
        # 全空行跳过
        if row.isna().all():
            continue

        # 行号
        line_no_val = row.iloc[col_index_by_field["line_no"]] if "line_no" in col_index_by_field else None
        line_no = parse_int(line_no_val)

        # 若行号为空且整行几乎没数据就直接跳
        if line_no is None:
            if all(_safe_str(v) == "" for v in row):
                continue
            errors.append(
                ValidationError(
                    model="BOMItem",
                    field="line_no",
                    message="无法解析 BOM 行号，已使用 0 代替",
                    severity=Severity.WARNING,
                    row_index=row_idx,
                    value=line_no_val,
                    sheet=sheet_name,
                )
            )
            line_no = 0

        def _get_field(field: str) -> str:
            col = col_index_by_field.get(field)
            if col is None:
                return ""
            return _safe_str(row.iloc[col])

        qty_val = row.iloc[col_index_by_field["quantity"]] if "quantity" in col_index_by_field else None
        quantity = parse_decimal(qty_val) or Decimal("0")

        item = BOMItem(
            line_no=line_no,
            group_level1=_get_field("group_level1"),
            group_level2=_get_field("group_level2"),
            group_level3=_get_field("group_level3"),
            group_level4=_get_field("group_level4"),
            group_level5=_get_field("group_level5"),
            group_code=_get_field("group_code"),
            material_code=_get_field("material_code"),
            name=_get_field("name"),
            spec=_get_field("spec"),
            unit=_get_field("unit"),
            quantity=quantity,
            remark=_get_field("remark") or None,
        )
        bom_items.append(item)

    return BOMImportResult(
        project=project,
        product=product,
        bom_items=bom_items,
        errors=errors,
    )
