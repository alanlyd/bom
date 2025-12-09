from test1 import import_materials, import_bom, ImportContext

# 1. 先导入物料主数据
mat_result = import_materials("物料表（09.11）.xlsx")
print("物料条数:", len(mat_result.materials))
for err in mat_result.errors:
    print("物料错误:", err.message)

# 2. 再导入 BOM，并做物料编码 Exists + 单位字典校验
ctx = ImportContext(
    valid_units=["台", "套", "只", "个", "条", "米"],
)


bom_result = import_bom(
    "BOM.xlsm",
    material_result=mat_result,
    ctx=ctx,
)

print("BOM 行数:", len(bom_result.bom_items))
for err in bom_result.errors:
    print("BOM 错误:", err.message)
