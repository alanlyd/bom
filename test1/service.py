from __future__ import annotations

from typing import Optional, Set

from .models import (
    ImportContext,
    MaterialImportResult,
    BOMImportResult,
)
from .parsers import parse_material_excel, parse_bom_excel
from .validators import (
    validate_project,
    validate_product,
    validate_materials,
    validate_material_groups,
    validate_bom_items,
)


def import_materials(
    file_path: str,
    sheet_name: str = None,
) -> MaterialImportResult:
    """
    物料主数据导入入口：
    1. 调用解析
    2. 运行校验规则
    """
    result = parse_material_excel(
        file_path=file_path,
        sheet_name=sheet_name or "Sheet1",
    )

    errors = list(result.errors)
    errors.extend(validate_materials(result.materials))
    errors.extend(validate_material_groups(result.material_groups))
    result.errors = errors
    return result


def import_bom(
    file_path: str,
    material_result: Optional[MaterialImportResult] = None,
    ctx: Optional[ImportContext] = None,
    sheet_name: str = None,
) -> BOMImportResult:
    """
    BOM 导入入口：
    1. 解析项目/产品头信息 + BOMItem
    2. 根据 ctx 和物料主数据进行 Exists / InList 等校验
    """
    base_ctx = ctx or ImportContext()
    material_master = material_result.materials if material_result else []

    # 合并现有物料编码：数据库已有 + 本次导入的物料主数据
    existing_codes: Set[str] = set(base_ctx.existing_material_codes or [])
    existing_codes.update(m.material_code for m in material_master)

    effective_ctx = ImportContext(
        valid_units=base_ctx.valid_units,
        existing_material_codes=list(existing_codes),
    )

    result = parse_bom_excel(
        file_path=file_path,
        sheet_name=sheet_name or "Sheet1",
    )

    errors = list(result.errors)

    if result.project:
        errors.extend(validate_project(result.project))
    if result.product:
        errors.extend(validate_product(result.product, effective_ctx))

    errors.extend(
        validate_bom_items(
            result.bom_items,
            ctx=effective_ctx,
            material_master=material_master,
        )
    )

    result.errors = errors
    return result
