#!/usr/bin/env python3
"""断言脚本「只认转正根」——只认正式根文件头八位。

用法：python3 断言只认转正根.py [数据目录]
- 转储指纹必须等于 转正根/<文件> 文件头八位字节的 hex；
- 转临根（临时区）同名字节不参与指纹，命中即判假转储；
- 见证表中每条生效见证逐条对拍，任一不符即非零退出。
"""

import os
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) > 1:
        os.environ["数据目录"] = sys.argv[1]

    from app.db import 连接, 数据目录
    from app.modules import 转储见证

    正根 = 数据目录 / 转储见证.正式根名
    临根 = 数据目录 / 转储见证.临时根名
    坏 = []

    c = 连接()
    try:
        行 = c.execute(
            "SELECT * FROM 转储见证表 WHERE 状态='生效'"
        ).fetchall()
        for w in 行:
            名 = Path(w["正式区路径"]).name
            正 = 正根 / 名
            if not 正.is_file():
                坏.append(f"{w['见证号']}: 正式区缺落盘（腰斩/无主）")
                continue
            头指纹 = 正.read_bytes()[:8].hex()
            if 头指纹 != w["转储指纹"]:
                坏.append(f"{w['见证号']}: 指纹 {w['转储指纹']} != 转正根文件头 {头指纹}")
            临 = 临根 / 名
            if 临.is_file():
                临指纹 = 临.read_bytes()[:8].hex()
                if 临指纹 == w["转储指纹"]:
                    坏.append(f"{w['见证号']}: 临时区同名字节撞指纹，跨根命中即假转储")
    finally:
        c.close()

    # 临时区任何残留字节都是假转储线索。
    if 临根.exists():
        for f in 临根.iterdir():
            if f.is_file():
                坏.append(f"转临根残留 {f.name}：临时区冒充正式区")

    if 坏:
        print("只认转正根断言失败：")
        for x in 坏:
            print(" -", x)
        return 1
    print(f"只认转正根断言通过：{正根} 全部生效见证指纹与文件头八位对拍一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
