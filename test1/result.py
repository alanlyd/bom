# result.py

import json
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from test1 import import_materials, import_bom, ImportContext, Severity  # 按你实际包名修改


class BOMJSONEncoder(json.JSONEncoder):
    """把 date / datetime / Decimal / Enum 统一转成 JSON 能接受的类型"""
    def default(self, obj):
        # 日期 → ISO 字符串
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()

        # Decimal → float 或 str（二选一，看你需求）
        if isinstance(obj, Decimal):
            # return str(obj)   # 如果你很在意精度，用这个
            return float(obj)   # 如果方便前端算数，用这个

        # Enum → 它的 value（比如 Severity.ERROR.value == "Error"）
        if isinstance(obj, Enum):
            return obj.value

        return super().default(obj)


def main():
    # 1. 导入物料
    mat_result = import_materials("物料表（09.11）.xlsx")

    # 2. 导入 BOM
    ctx = ImportContext(
        valid_units=["台", "套", "只", "个", "条", "米"],
    )
    bom_result = import_bom(
        "BOM.xlsm",
        material_result=mat_result,
        ctx=ctx,
    )

    output = {
        "material_import": mat_result.to_dict(),
        "bom_import": bom_result.to_dict(),
    }

    json_text = json.dumps(
        output,
        ensure_ascii=False,
        indent=2,
        cls=BOMJSONEncoder,   # ⭐ 就是这里
    )

    out_path = Path("import_result.json")
    out_path.write_text(json_text, encoding="utf-8")
    print(f"导入完成，结果已写入: {out_path.resolve()}")


if __name__ == "__main__":
    main()
