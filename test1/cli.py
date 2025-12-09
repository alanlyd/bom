from __future__ import annotations

import argparse
import json
from typing import Optional

from test1.models import ImportContext
from test1.service import import_materials, import_bom


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="bom-import",
        description="BOM / 物料主数据 Excel 导入工具",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 物料导入
    p_mat = subparsers.add_parser("material", help="导入物料主数据")
    p_mat.add_argument("excel", help="物料主数据 Excel 路径")
    p_mat.add_argument("--sheet", default="Sheet1", help="Sheet 名（默认 Sheet1）")

    # BOM 导入
    p_bom = subparsers.add_parser("bom", help="导入 BOM（可结合物料主数据做校验）")
    p_bom.add_argument("excel", help="BOM Excel 路径")
    p_bom.add_argument("--sheet", default="Sheet1", help="Sheet 名（默认 Sheet1）")
    p_bom.add_argument("--material-excel", help="可选：物料主数据 Excel，用于 Exists 校验")
    p_bom.add_argument(
        "--unit",
        action="append",
        dest="units",
        help="合法单位（可多次指定），如：--unit 台 --unit 套",
    )

    args = parser.parse_args(argv)

    if args.command == "material":
        result = import_materials(args.excel, sheet_name=args.sheet)
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    elif args.command == "bom":
        mat_result = None
        if args.material_excel:
            mat_result = import_materials(args.material_excel)

        ctx = ImportContext(
            valid_units=args.units or None,
        )
        result = import_bom(
            args.excel,
            material_result=mat_result,
            ctx=ctx,
            sheet_name=args.sheet,
        )
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
