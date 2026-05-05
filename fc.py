#%%
import xlwings as xw
import json

excel_path = r'D:\IGame\Sugar Bang Bang\H021(92).xlsx'
js_path = r'D:\IGame\Sugar Bang Bang\data.js'
js_path1 = r'D:\IGame\Sugar Bang Bang\demo\data.js'
def extract_range(sheet, range_str, key_name):
    """抓取指定范围的数据并转置"""
    val = sheet.range(range_str).value
    if not isinstance(val[0], list):
        val = [val]
    val = [list(col) for col in zip(*val)]
    
    # 如果转置后每个元素都是单元素列表，则展平为一维向量
    if all(isinstance(col, list) and len(col) == 1 for col in val):
        val = [col[0] for col in val]
    
    # 将浮点数转换为整数
    def convert_to_int(item):
        if isinstance(item, list):
            return [convert_to_int(x) for x in item]
        elif isinstance(item, float):
            return int(item)
        else:
            return item
    
    val = convert_to_int(val)
    
    return {key_name: val}

def extract_range_no_transpose(sheet, range_str, key_name):
    """抓取指定范围的数据，不转置"""
    val = sheet.range(range_str).value
    if not isinstance(val, list):
        val = [val]
    elif not isinstance(val[0], list):
        val = [val]
    
    # 将浮点数转换为整数
    def convert_to_int(item):
        if isinstance(item, list):
            return [convert_to_int(x) for x in item]
        elif isinstance(item, float):
            return int(item)
        else:
            return item
    
    val = convert_to_int(val)
    
    return {key_name: val}

app = xw.App(visible=False)
wb = app.books.open(excel_path)

output = {}

# Overview sheet
sht1 = wb.sheets['Overview']
output.update(extract_range(sht1, 'B34:D41', 'linkpoint'))
# BaseGameSymbol sheet
sht2 = wb.sheets['Base Game Symbol']
# Symbol 1-5
output.update(extract_range(sht2, 'Q4:U153', 'baseGameSymbol1'))
output.update(extract_range(sht2, 'W4:AA153', 'baseGameSymbolWeight1'))
output.update(extract_range(sht2, 'AE3:AI36', 'BaseGameDrop1_1'))
output.update(extract_range(sht2, 'AE40:AI73', 'BaseGameDrop1_2'))
output.update(extract_range(sht2, 'AE77:AI110', 'BaseGameDrop1_3'))
output.update(extract_range(sht2, 'AE114:AI147', 'BaseGameDrop1_4'))
output.update(extract_range(sht2, 'B41:B48', 'baseGameMY1'))
output.update(extract_range(sht2, 'B51:F55', 'baseGameEX1'))

output.update(extract_range(sht2, 'BB4:BF153', 'baseGameSymbol2'))
output.update(extract_range(sht2, 'BH4:BL153', 'baseGameSymbolWeight2'))
output.update(extract_range(sht2, 'BP3:BT36', 'BaseGameDrop2_1'))
output.update(extract_range(sht2, 'BP40:BT73', 'BaseGameDrop2_2'))
output.update(extract_range(sht2, 'BP77:BT110', 'BaseGameDrop2_3'))
output.update(extract_range(sht2, 'BP114:BT147', 'BaseGameDrop2_4'))
output.update(extract_range(sht2, 'AM41:AM48', 'baseGameMY2'))
output.update(extract_range(sht2, 'AM51:AQ55', 'baseGameEX2'))

output.update(extract_range(sht2, 'CM4:CQ153', 'baseGameSymbol3'))
output.update(extract_range(sht2, 'CS4:CW153', 'baseGameSymbolWeight3'))
output.update(extract_range(sht2, 'DA3:DE36', 'BaseGameDrop3_1'))
output.update(extract_range(sht2, 'DA40:DE73', 'BaseGameDrop3_2'))
output.update(extract_range(sht2, 'DA77:DE110', 'BaseGameDrop3_3'))
output.update(extract_range(sht2, 'DA114:DE147', 'BaseGameDrop3_4'))
output.update(extract_range(sht2, 'BX41:BX48', 'baseGameMY3'))
output.update(extract_range(sht2, 'BX51:CB55', 'baseGameEX3'))

output.update(extract_range(sht2, 'DX4:EB153', 'baseGameSymbol4'))
output.update(extract_range(sht2, 'ED4:EH153', 'baseGameSymbolWeight4'))
output.update(extract_range(sht2, 'EL3:EP36', 'BaseGameDrop4_1'))
output.update(extract_range(sht2, 'EL40:EP73', 'BaseGameDrop4_2'))
output.update(extract_range(sht2, 'EL77:EP110', 'BaseGameDrop4_3'))
output.update(extract_range(sht2, 'EL114:EP147', 'BaseGameDrop4_4'))
output.update(extract_range(sht2, 'DI41:DI48', 'baseGameMY4'))
output.update(extract_range(sht2, 'DI51:DM55', 'baseGameEX4'))

output.update(extract_range(sht2, 'FI4:FM153', 'baseGameSymbol5'))
output.update(extract_range(sht2, 'FO4:FS153', 'baseGameSymbolWeight5'))
output.update(extract_range(sht2, 'FW3:GA36', 'BaseGameDrop5_1'))
output.update(extract_range(sht2, 'FW40:GA73', 'BaseGameDrop5_2'))
output.update(extract_range(sht2, 'FW77:GA110', 'BaseGameDrop5_3'))
output.update(extract_range(sht2, 'FW114:GA147', 'BaseGameDrop5_4'))
output.update(extract_range(sht2, 'ET41:ET48', 'baseGameMY5'))
output.update(extract_range(sht2, 'ET51:EX55', 'baseGameEX5'))

output.update(extract_range(sht2, 'GT4:GX153', 'baseGameSymbol6'))
output.update(extract_range(sht2, 'GZ4:HD153', 'baseGameSymbolWeight6'))
output.update(extract_range(sht2, 'HH3:HL36', 'BaseGameDrop6_1'))
output.update(extract_range(sht2, 'HH40:HL73', 'BaseGameDrop6_2'))
output.update(extract_range(sht2, 'HH77:HL110', 'BaseGameDrop6_3'))
output.update(extract_range(sht2, 'HH114:HL147', 'BaseGameDrop6_4'))
output.update(extract_range(sht2, 'GE41:GE48', 'baseGameMY6'))
output.update(extract_range(sht2, 'GE51:GI55', 'baseGameEX6'))

sht3 = wb.sheets['Description']
output.update(extract_range(sht3, 'D11:D16', 'basewheel'))
output.update(extract_range(sht3, 'G11:G16', 'Freewheel'))
output.update(extract_range(sht3, 'J11:J16', 'Superwheel'))

sht4 = wb.sheets['Free Game Symbol']
output.update(extract_range(sht4, 'Q4:U153', 'FreeGameSymbol1'))
output.update(extract_range(sht4, 'W4:AA153', 'FreeGameSymbolWeight1'))
output.update(extract_range(sht4, 'AE3:AI36', 'FreeGameDrop1_1'))
output.update(extract_range(sht4, 'AE40:AI73', 'FreeGameDrop1_2'))
output.update(extract_range(sht4, 'AE77:AI110', 'FreeGameDrop1_3'))
output.update(extract_range(sht4, 'AE114:AI147', 'FreeGameDrop1_4'))
output.update(extract_range(sht4, 'B41:B48', 'FreeGameMY1'))
output.update(extract_range(sht4, 'B51:F55', 'FreeGameEX1'))

output.update(extract_range(sht4, 'BB4:BF153', 'FreeGameSymbol2'))
output.update(extract_range(sht4, 'BH4:BL153', 'FreeGameSymbolWeight2'))
output.update(extract_range(sht4, 'BP3:BT36', 'FreeGameDrop2_1'))
output.update(extract_range(sht4, 'BP40:BT73', 'FreeGameDrop2_2'))
output.update(extract_range(sht4, 'BP77:BT110', 'FreeGameDrop2_3'))
output.update(extract_range(sht4, 'BP114:BT147', 'FreeGameDrop2_4'))
output.update(extract_range(sht4, 'AM41:AM48', 'FreeGameMY2'))
output.update(extract_range(sht4, 'AM51:AQ55', 'FreeGameEX2'))

output.update(extract_range(sht4, 'CM4:CQ153', 'FreeGameSymbol3'))
output.update(extract_range(sht4, 'CS4:CW153', 'FreeGameSymbolWeight3'))
output.update(extract_range(sht4, 'DA3:DE36', 'FreeGameDrop3_1'))
output.update(extract_range(sht4, 'DA40:DE73', 'FreeGameDrop3_2'))
output.update(extract_range(sht4, 'DA77:DE110', 'FreeGameDrop3_3'))
output.update(extract_range(sht4, 'DA114:DE147', 'FreeGameDrop3_4'))
output.update(extract_range(sht4, 'BX41:BX48', 'FreeGameMY3'))
output.update(extract_range(sht4, 'BX51:CB55', 'FreeGameEX3'))

output.update(extract_range(sht4, 'DX4:EB153', 'FreeGameSymbol4'))
output.update(extract_range(sht4, 'ED4:EH153', 'FreeGameSymbolWeight4'))
output.update(extract_range(sht4, 'EL3:EP36', 'FreeGameDrop4_1'))
output.update(extract_range(sht4, 'EL40:EP73', 'FreeGameDrop4_2'))
output.update(extract_range(sht4, 'EL77:EP110', 'FreeGameDrop4_3'))
output.update(extract_range(sht4, 'EL114:EP147', 'FreeGameDrop4_4'))
output.update(extract_range(sht4, 'DI41:DI48', 'FreeGameMY4'))
output.update(extract_range(sht4, 'DI51:DM55', 'FreeGameEX4'))

output.update(extract_range(sht4, 'FI4:FM153', 'FreeGameSymbol5'))
output.update(extract_range(sht4, 'FO4:FS153', 'FreeGameSymbolWeight5'))
output.update(extract_range(sht4, 'FW3:GA36', 'FreeGameDrop5_1'))
output.update(extract_range(sht4, 'FW40:GA73', 'FreeGameDrop5_2'))
output.update(extract_range(sht4, 'FW77:GA110', 'FreeGameDrop5_3'))
output.update(extract_range(sht4, 'FW114:GA147', 'FreeGameDrop5_4'))
output.update(extract_range(sht4, 'ET41:ET48', 'FreeGameMY5'))
output.update(extract_range(sht4, 'ET51:EX55', 'FreeGameEX5'))

output.update(extract_range(sht4, 'GT4:GX153', 'FreeGameSymbol6'))
output.update(extract_range(sht4, 'GZ4:HD153', 'FreeGameSymbolWeight6'))
output.update(extract_range(sht4, 'HH3:HL36', 'FreeGameDrop6_1'))
output.update(extract_range(sht4, 'HH40:HL73', 'FreeGameDrop6_2'))
output.update(extract_range(sht4, 'HH77:HL110', 'FreeGameDrop6_3'))
output.update(extract_range(sht4, 'HH114:HL147', 'FreeGameDrop6_4'))
output.update(extract_range(sht4, 'GE41:GE48', 'FreeGameMY6'))
output.update(extract_range(sht4, 'GE51:GI55', 'FreeGameEX6'))

sht5 = wb.sheets['Super Free Game Symbol']
output.update(extract_range(sht5, 'Q4:U153', 'SuperFreeGameSymbol1'))
output.update(extract_range(sht5, 'W4:AA153', 'SuperFreeGameSymbolWeight1'))
output.update(extract_range(sht5, 'AE3:AI36', 'SuperFreeGameDrop1_1'))
output.update(extract_range(sht5, 'AE40:AI73', 'SuperFreeGameDrop1_2'))
output.update(extract_range(sht5, 'AE77:AI110', 'SuperFreeGameDrop1_3'))
output.update(extract_range(sht5, 'AE114:AI147', 'SuperFreeGameDrop1_4'))
output.update(extract_range(sht5, 'B41:B48', 'SuperFreeGameMY1'))
output.update(extract_range(sht5, 'B51:F55', 'SuperFreeGameEX1'))

output.update(extract_range(sht5, 'BB4:BF153', 'SuperFreeGameSymbol2'))
output.update(extract_range(sht5, 'BH4:BL153', 'SuperFreeGameSymbolWeight2'))
output.update(extract_range(sht5, 'BP3:BT36', 'SuperFreeGameDrop2_1'))
output.update(extract_range(sht5, 'BP40:BT73', 'SuperFreeGameDrop2_2'))
output.update(extract_range(sht5, 'BP77:BT110', 'SuperFreeGameDrop2_3'))
output.update(extract_range(sht5, 'BP114:BT147', 'SuperFreeGameDrop2_4'))
output.update(extract_range(sht5, 'AM41:AM48', 'SuperFreeGameMY2'))
output.update(extract_range(sht5, 'AM51:AQ55', 'SuperFreeGameEX2'))

output.update(extract_range(sht5, 'CM4:CQ153', 'SuperFreeGameSymbol3'))
output.update(extract_range(sht5, 'CS4:CW153', 'SuperFreeGameSymbolWeight3'))
output.update(extract_range(sht5, 'DA3:DE36', 'SuperFreeGameDrop3_1'))
output.update(extract_range(sht5, 'DA40:DE73', 'SuperFreeGameDrop3_2'))
output.update(extract_range(sht5, 'DA77:DE110', 'SuperFreeGameDrop3_3'))
output.update(extract_range(sht5, 'DA114:DE147', 'SuperFreeGameDrop3_4'))
output.update(extract_range(sht5, 'BX41:BX48', 'SuperFreeGameMY3'))
output.update(extract_range(sht5, 'BX51:CB55', 'SuperFreeGameEX3'))

output.update(extract_range(sht5, 'DX4:EB153', 'SuperFreeGameSymbol4'))
output.update(extract_range(sht5, 'ED4:EH153', 'SuperFreeGameSymbolWeight4'))
output.update(extract_range(sht5, 'EL3:EP36', 'SuperFreeGameDrop4_1'))
output.update(extract_range(sht5, 'EL40:EP73', 'SuperFreeGameDrop4_2'))
output.update(extract_range(sht5, 'EL77:EP110', 'SuperFreeGameDrop4_3'))
output.update(extract_range(sht5, 'EL114:EP147', 'SuperFreeGameDrop4_4'))
output.update(extract_range(sht5, 'DI41:DI48', 'SuperFreeGameMY4'))
output.update(extract_range(sht5, 'DI51:DM55', 'SuperFreeGameEX4'))

output.update(extract_range(sht5, 'FI4:FM153', 'SuperFreeGameSymbol5'))
output.update(extract_range(sht5, 'FO4:FS153', 'SuperFreeGameSymbolWeight5'))
output.update(extract_range(sht5, 'FW3:GA36', 'SuperFreeGameDrop5_1'))
output.update(extract_range(sht5, 'FW40:GA73', 'SuperFreeGameDrop5_2'))
output.update(extract_range(sht5, 'FW77:GA110', 'SuperFreeGameDrop5_3'))
output.update(extract_range(sht5, 'FW114:GA147', 'SuperFreeGameDrop5_4'))
output.update(extract_range(sht5, 'ET41:ET48', 'SuperFreeGameMY5'))
output.update(extract_range(sht5, 'ET51:EX55', 'SuperFreeGameEX5'))

output.update(extract_range(sht5, 'GT4:GX153', 'SuperFreeGameSymbol6'))
output.update(extract_range(sht5, 'GZ4:HD153', 'SuperFreeGameSymbolWeight6'))
output.update(extract_range(sht5, 'HH3:HL36', 'SuperFreeGameDrop6_1'))
output.update(extract_range(sht5, 'HH40:HL73', 'SuperFreeGameDrop6_2'))
output.update(extract_range(sht5, 'HH77:HL110', 'SuperFreeGameDrop6_3'))
output.update(extract_range(sht5, 'HH114:HL147', 'SuperFreeGameDrop6_4'))
output.update(extract_range(sht5, 'GE41:GE48', 'SuperFreeGameMY6'))
output.update(extract_range(sht5, 'GE51:GI55', 'SuperFreeGameEX6'))

wb.close()
app.quit()

# 将数据写入 data.js
with open(js_path, 'w', encoding='utf-8') as f:
    f.write('const data = ')
    json.dump(output, f, indent=2, ensure_ascii=False)
    f.write(';')
with open(js_path1, 'w', encoding='utf-8') as f:
    f.write('const data = ')
    json.dump(output, f, indent=2, ensure_ascii=False)
    f.write(';')
print(f'数据已保存到 {js_path}')
# %%
import numpy as np
from numba import njit, prange

@njit(parallel=True)
def trials_over_target(a: float, b: int, c: int) -> np.ndarray:
    out = np.empty(c, dtype=np.float64)
    for i in prange(c):
        success = 0
        trials = 0
        while success < b:
            trials += 1
            # 每次以機率 a 成功
            if np.random.random() < a:
                success += 1
        out[i] = trials / 1000 * 5
    return out

a, b, c = 0.74343168, 80, 10000000
a1=trials_over_target(a, b, c)
# %%
