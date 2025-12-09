from __future__ import annotations

from typing import List, Optional, Sequence, Set

from .models import (
    Severity,
    ValidationError,
    Project,
    Product,
    Material,
    MaterialGroup,
    BOMItem,
    ImportContext,
)


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def validate_project(project: Project) -> List[ValidationError]:
    errors: List[ValidationError] = []
    if _is_blank(project.project_name):
        errors.append(
            ValidationError(
                model="Project",
                field="project_name",
                message="项目名称不能为空，请检查头信息“用户名称（项目名称）”",
                severity=Severity.ERROR,
            )
        )
    if _is_blank(project.contract_no):
        errors.append(
            ValidationError(
                model="Project",
                field="contract_no",
                message="合同编号（项目号）不能为空，请检查头信息",
                severity=Severity.ERROR,
            )
        )
    if project.created_date is None:
        errors.append(
            ValidationError(
                model="Project",
                field="created_date",
                message="项目日期不能为空，请检查头信息“下达生产任务日期”",
                severity=Severity.ERROR,
            )
        )
    return errors


def validate_product(product: Product, ctx: Optional[ImportContext] = None) -> List[ValidationError]:
    errors: List[ValidationError] = []
    if _is_blank(product.product_name):
        errors.append(
            ValidationError(
                model="Product",
                field="product_name",
                message="产品名称不能为空，请检查头信息“产品名称”",
                severity=Severity.ERROR,
            )
        )

    # 单位是否在单位字典中存在
    if ctx and ctx.valid_units is not None:
        if product.unit not in ctx.valid_units:
            errors.append(
                ValidationError(
                    model="Product",
                    field="unit",
                    message=f"单位不合法：{product.unit}，请使用字典中的单位",
                    severity=Severity.ERROR,
                )
            )
    return errors


def validate_materials(materials: Sequence[Material]) -> List[ValidationError]:
    errors: List[ValidationError] = []
    seen_codes: Set[str] = set()

    for idx, m in enumerate(materials):
        # 编码必填
        if _is_blank(m.material_code):
            errors.append(
                ValidationError(
                    model="Material",
                    field="material_code",
                    message="物料编码为空，请检查物料表",
                    severity=Severity.ERROR,
                    row_index=idx,
                    value=m.material_code,
                )
            )

        # 名称必填（注意：我们在解析阶段已经做了自动补全，这里一般不会再触发）
        if _is_blank(m.name):
            errors.append(
                ValidationError(
                    model="Material",
                    field="name",
                    message="物料名称不能为空",
                    severity=Severity.ERROR,
                    row_index=idx,
                    value=m.name,
                )
            )

        # 如果你真的还想在这里再做重复检测，推荐只 Warning：
        if m.material_code in seen_codes:
            errors.append(
                ValidationError(
                    model="Material",
                    field="material_code",
                    message=f"物料编码 {m.material_code} 在导入结果中重复（可能由清洗逻辑导致），建议检查",
                    severity=Severity.WARNING,
                    row_index=idx,
                    value=m.material_code,
                )
            )
        else:
            seen_codes.add(m.material_code)

    return errors


def validate_material_groups(groups: Sequence[MaterialGroup]) -> List[ValidationError]:
    errors: List[ValidationError] = []
    seen_group_codes: Set[str] = set()

    for idx, g in enumerate(groups):
        code = g.group_code
        if not _is_blank(code):
            if code in seen_group_codes:
                errors.append(
                    ValidationError(
                        model="MaterialGroup",
                        field="group_code",
                        message="发现重复的物料分组编码，请确认是否合理",
                        severity=Severity.WARNING,
                        row_index=idx,
                        value=code,
                    )
                )
            else:
                seen_group_codes.add(code)
    return errors


def validate_bom_items(
    bom_items: Sequence[BOMItem],
    ctx: Optional[ImportContext] = None,
    material_master: Optional[Sequence[Material]] = None,
) -> List[ValidationError]:
    errors: List[ValidationError] = []

    # 构造物料编码集合，用于 Exists 校验
    master_codes: Set[str] = set()
    if material_master:
        master_codes.update(m.material_code for m in material_master if not _is_blank(m.material_code))
    if ctx and ctx.existing_material_codes:
        master_codes.update(code for code in ctx.existing_material_codes if not _is_blank(code))

    valid_units: Optional[Set[str]] = set(ctx.valid_units) if ctx and ctx.valid_units is not None else None

    for idx, item in enumerate(bom_items):
        # 行号 > 0
        if item.line_no is None or item.line_no <= 0:
            errors.append(
                ValidationError(
                    model="BOMItem",
                    field="line_no",
                    message="序号必须为正整数",
                    severity=Severity.ERROR,
                    row_index=idx,
                    value=item.line_no,
                )
            )

        # 数量 > 0
        if item.quantity is None or item.quantity <= 0:
            errors.append(
                ValidationError(
                    model="BOMItem",
                    field="quantity",
                    message="数量必须大于0",
                    severity=Severity.ERROR,
                    row_index=idx,
                    value=item.quantity,
                )
            )

        # 物料编码 Exists
        if master_codes and not _is_blank(item.material_code):
            if item.material_code not in master_codes:
                errors.append(
                    ValidationError(
                        model="BOMItem",
                        field="material_code",
                        message="物料编码不存在，请先维护物料主数据",
                        severity=Severity.ERROR,
                        row_index=idx,
                        value=item.material_code,
                    )
                )

        # 单位在单位字典中
        if valid_units is not None:
            if _is_blank(item.unit) or item.unit not in valid_units:
                errors.append(
                    ValidationError(
                        model="BOMItem",
                        field="unit",
                        message=f"物料单位不合法，请使用字典中的单位（当前：{item.unit}）",
                        severity=Severity.ERROR,
                        row_index=idx,
                        value=item.unit,
                    )
                )

    return errors
