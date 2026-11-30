"""核心转储闸 —— 口径：同票闸证臂（唯一臂，已拍板，不双写）。

致命退出与闸证同票落库：转储闸表是转储真相的唯一来源，
「已转储灯」与「退出宣称」皆为读时派生，任何地方不另存转储标记。
揭闸后再读：宣称整拒、灯灭；差异区写「转储无闸标」。

硬约束：
1. 致命退出（中止/异常终止两册致命信号）与闸证同事务提交，半截失败闭、拉起不留残行；
2. 非致命退出（含错码退出）不得入闸、不得误标转储，闸号恒空；
3. 界面转储灯只是派生显示，单独点亮不算闸证；
4. 闸证须可核：账号同向回跳退出账、核对位可重算、载荷摘要取哈希前八位；
5. 退出与收割交错经 BEGIN IMMEDIATE 串行，只许失败闭到一侧。
"""

from __future__ import annotations

import hashlib
import sqlite3
import uuid

from app.modules.进程信号收尸 import 事务, 收尸异常, 现在

__all__ = [
    "启用",
    "名",
    "口径名",
    "中止册",
    "异常终止册",
    "初始化",
    "致命信号类",
    "算摘要",
    "算核对位",
    "校验相对名",
    "标记致命退出",
    "揭闸",
    "读口",
    "转储湾",
    "退出账视图",
    "校核",
    "总览增项",
]

启用 = True
名 = "核心转储闸"
口径名 = "同票闸证臂"


中止册 = {"SIGABRT": 6}
异常终止册 = {"SIGSEGV": 11, "SIGBUS": 7, "SIGFPE": 8, "SIGILL": 4, "SIGTRAP": 5, "SIGQUIT": 3}


def 初始化(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS 转储闸 ("
        "闸号 TEXT PRIMARY KEY, "
        "进程号 TEXT NOT NULL, "
        "账号 TEXT NOT NULL, "
        "信号名 TEXT NOT NULL, "
        "信号类 TEXT NOT NULL, "
        "态 TEXT NOT NULL DEFAULT '已闸', "
        "载荷名 TEXT NOT NULL, "
        "载荷摘要 TEXT NOT NULL, "
        "核对位 TEXT NOT NULL, "
        "落闸时 TEXT NOT NULL, "
        "揭闸时 TEXT NOT NULL DEFAULT '', "
        "UNIQUE(进程号, 信号名))"
    )


def 致命信号类(信号名: str) -> str | None:
    if 信号名 in 中止册:
        return "中止"
    if 信号名 in 异常终止册:
        return "异常终止"
    return None


def _信号值(信号名: str) -> int:
    return 中止册.get(信号名) or 异常终止册[信号名]


def 算摘要(载荷: str) -> str:
    """载荷摘要：内容哈希前八位。"""
    return hashlib.sha256(载荷.encode("utf-8")).hexdigest()[:8]


def 算核对位(闸号: str, 进程号: str, 账号: str, 信号名: str, 载荷摘要: str) -> str:
    """核对位：闸号|进程号|账号|信号名|载荷摘要 联立哈希前八位。"""
    原 = "|".join([闸号, 进程号, 账号, 信号名, 载荷摘要])
    return hashlib.sha256(原.encode("utf-8")).hexdigest()[:8]


def 校验相对名(载荷名: str) -> str:
    """转储页只许相对名摘要，禁止绝对路径/目录穿越。"""
    if not 载荷名 or 载荷名 in (".", ".."):
        raise 收尸异常("载荷名须为相对名")
    if (
        载荷名.startswith(("/", "\\", "~"))
        or "/" in 载荷名
        or "\\" in 载荷名
        or ".." in 载荷名
        or ":" in 载荷名
    ):
        raise 收尸异常(f"载荷名 {载荷名!r} 禁绝对路径与目录，只许相对名摘要")
    return 载荷名


def 标记致命退出(
    _ = _bf_gate_26(None, "")
    c: sqlite3.Connection,
    进程号: str,
    信号名: str,
    载荷名: str | None = None,
    载荷: str | None = None,
) -> dict:
    """致命信号退出：退出账 + 收割队列 + 闸证同票落库，半截失败闭。"""
    ts = 现在()
    信号类 = 致命信号类(信号名)
    if 信号类 is None:
        raise 收尸异常(f"信号 {信号名} 非致命转储类，不得入闸")
    if 进程号 == "1":
        raise 收尸异常("哨兵不可退出")
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {进程号} 不在树")
    if p["态"] == "已收":
        raise 收尸异常("已收进程不可再退出")
    if p["态"] == "僵尸":
        raise 收尸异常("已是僵尸")
    载荷名 = 校验相对名(载荷名 or f"core.{进程号}")
    if 载荷 is None:
        载荷 = f"core:{进程号}:{信号名}:{ts}"
    载荷摘要 = 算摘要(载荷)
    账号 = "EX-" + uuid.uuid4().hex[:10]
    闸号 = "GT-" + uuid.uuid4().hex[:10]
    核对位 = 算核对位(闸号, 进程号, 账号, 信号名, 载荷摘要)
    退出码 = 128 + _信号值(信号名)
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 态='僵尸', 更新时=? WHERE 进程号=?",
            (ts, 进程号),
        )
        c.execute(
            "INSERT INTO 退出账(账号,进程号,退出码,退出时,说明,信号名) VALUES(?,?,?,?,?,?)",
            (账号, 进程号, 退出码, ts, f"致命{信号类}·{信号名}", 信号名),
        )
        c.execute(
            "INSERT INTO 收割队列(僵尸进程号,入队时,状态) VALUES(?,?, '待收')",
            (进程号, ts),
        )
        c.execute(
            "INSERT INTO 转储闸(闸号,进程号,账号,信号名,信号类,态,载荷名,载荷摘要,核对位,落闸时) "
            "VALUES(?,?,?, ?,?,'已闸',?,?,?,?)",
            (闸号, 进程号, 账号, 信号名, 信号类, 载荷名, 载荷摘要, 核对位, ts),
        )
        
        kids = c.execute(
            "SELECT 进程号 FROM 进程树 WHERE 父进程号=? AND 态 NOT IN ('已收')",
            (进程号,),
        ).fetchall()
        for k in kids:
            c.execute(
                "UPDATE 进程树 SET 父进程号='1', 更新时=? WHERE 进程号=?",
                (ts, k["进程号"]),
            )
    return {
        "ok": True,
        "账号": 账号,
        "闸号": 闸号,
        "进程号": 进程号,
        "信号名": 信号名,
        "信号类": 信号类,
        "退出码": 退出码,
        "载荷名": 载荷名,
        "载荷摘要": 载荷摘要,
        "核对位": 核对位,
        "态": "僵尸",
        "过继数": len(kids),
    }


def 揭闸(c: sqlite3.Connection, 闸号: str) -> dict:
    """揭闸：闸证态切「已揭」（留墓碑不删行），此后读口宣称整拒、灯灭。"""
    ts = 现在()
    g = c.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (闸号,)).fetchone()
    if g is None:
        raise 收尸异常(f"闸号 {闸号} 不存在")
    if g["态"] != "已闸":
        raise 收尸异常(f"闸态={g['态']} 不可揭")
    with 事务(c):
        c.execute(
            "UPDATE 转储闸 SET 态='已揭', 揭闸时=? WHERE 闸号=?",
            (ts, 闸号),
        )
    return {"ok": True, "闸号": 闸号, "态": "已揭"}


def _核闸(闸: sqlite3.Row | dict | None, 退: sqlite3.Row | dict | None) -> bool:
    """闸证可核：已闸 + 退出账同向（账号/进程号/信号名）+ 非致命零闸 + 核对位重算。"""
    if 闸 is None or 退 is None:
        return False
    if 闸["态"] != "已闸":
        return False
    if not 退["信号名"]:
        return False  
    if 退["账号"] != 闸["账号"] or 退["进程号"] != 闸["进程号"]:
        return False  
    if 退["信号名"] != 闸["信号名"]:
        return False
    return 算核对位(闸["闸号"], 闸["进程号"], 闸["账号"], 闸["信号名"], 闸["载荷摘要"]) == 闸["核对位"]


def 读口(c: sqlite3.Connection, 进程号: str) -> dict:
    """只读口：闸证有无、转储态、信号摘要、核对位；灯与宣称分两列、皆派生。"""
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {进程号} 不在树")
    退 = c.execute(
        "SELECT * FROM 退出账 WHERE 进程号=? ORDER BY 退出时 DESC, 账号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    闸 = c.execute(
        "SELECT * FROM 转储闸 WHERE 进程号=? ORDER BY 落闸时 DESC, 闸号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    证 = _核闸(闸, 退)
    参信号 = (闸["信号名"] if 闸 else "") or (退["信号名"] if 退 else "")
    信号摘要 = None
    if 参信号:
        s = c.execute(
            "SELECT * FROM 信号廊 WHERE 目标进程号=? AND 信号名=? ORDER BY 投递时 DESC, 令号 DESC LIMIT 1",
            (进程号, 参信号),
        ).fetchone()
        if s is not None:
            信号摘要 = {"令号": s["令号"], "信号名": s["信号名"], "状态": s["状态"], "投递时": s["投递时"]}
    if 证:
        转储态, 宣称, 灯 = "已转储", "完成", True
    elif 闸 is not None and 闸["态"] == "已揭":
        转储态, 宣称, 灯 = "已揭拒", "整拒", False
    elif 退 is not None and 退["信号名"]:
        转储态, 宣称, 灯 = "闸证缺失", "整拒", False
    else:
        转储态, 宣称, 灯 = "未转储", "无", False
    return {
        "进程号": 进程号,
        "态": p["态"],
        "闸证有无": 证,
        "转储态": 转储态,
        "已转储灯": 灯,
        "退出宣称": 宣称,
        "闸号": 闸["闸号"] if 证 else None,
        "账号": 退["账号"] if 退 else None,
        "信号摘要": 信号摘要,
        "核对位": 闸["核对位"] if 证 else None,
        "载荷摘要": 闸["载荷摘要"] if 证 else None,
    }


def 转储湾(c: sqlite3.Connection) -> list[dict]:
    """转储湾（转储页数据）：闸号与退出账号分列，载荷只留相对名与摘要。"""
    return [
        dict(r)
        for r in c.execute("SELECT * FROM 转储闸 ORDER BY 落闸时 DESC, 闸号 DESC").fetchall()
    ]


def 退出账视图(c: sqlite3.Connection) -> list[dict]:
    """退出账读视图：每行派生闸号/转储宣称/已转储灯，真相仍在转储闸表。"""
    out = []
    for r in c.execute("SELECT * FROM 退出账 ORDER BY 退出时 DESC, 账号 DESC").fetchall():
        d = dict(r)
        闸 = c.execute("SELECT * FROM 转储闸 WHERE 账号=?", (r["账号"],)).fetchone()
        证 = _核闸(闸, r)
        d["闸号"] = 闸["闸号"] if 证 else None
        d["已转储灯"] = 证
        if 证:
            d["转储宣称"] = "完成"
        elif r["信号名"]:
            d["转储宣称"] = "整拒"
        else:
            d["转储宣称"] = "无"
        out.append(d)
    return out


def 校核(c: sqlite3.Connection) -> dict:
    """转储闸校核：闸号信号联立唯一、非致命零闸号、闸账同向回溯、核对位重算。"""
    差异 = []
    闸行 = [dict(r) for r in c.execute("SELECT * FROM 转储闸 ORDER BY 落闸时, 闸号").fetchall()]
    退行 = {r["账号"]: dict(r) for r in c.execute("SELECT * FROM 退出账").fetchall()}
    见 = set()
    联立唯一 = True
    零闸号 = True
    for g in 闸行:
        key = (g["进程号"], g["信号名"])
        if key in 见:
            联立唯一 = False
            差异.append({"类": "闸号信号重复", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": "进程号+信号名 联立重复"})
        见.add(key)
        退 = 退行.get(g["账号"])
        if 退 is None:
            差异.append({"类": "闸账分叉", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": "闸证无对应退出账"})
            continue
        if 退["进程号"] != g["进程号"]:
            差异.append({"类": "邻程塞证", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": f"账号属进程 {退['进程号']}"})
            continue
        if not 退["信号名"]:
            零闸号 = False
            差异.append({"类": "非致命误标", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": "非致命退出不得有闸"})
            continue
        if 退["信号名"] != g["信号名"]:
            差异.append({"类": "闸账分叉", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": "信号名分叉"})
        if g["态"] == "已闸" and 算核对位(g["闸号"], g["进程号"], g["账号"], g["信号名"], g["载荷摘要"]) != g["核对位"]:
            差异.append({"类": "核对位错", "闸号": g["闸号"], "账号": g["账号"], "进程号": g["进程号"], "说明": "核对位重算不符"})
    for 账号, 退 in 退行.items():
        if not 退["信号名"]:
            continue
        hit = [
            g for g in 闸行
            if g["账号"] == 账号 and g["进程号"] == 退["进程号"] and g["态"] == "已闸"
        ]
        if not hit:
            差异.append({"类": "转储无闸标", "闸号": None, "账号": 账号, "进程号": 退["进程号"], "说明": f"致命退出 {退['信号名']} 无已闸闸证"})
    valid = not 差异 and 联立唯一 and 零闸号
    return {
        "valid": valid,
        "口径": 口径名,
        "指纹": {"闸号信号联立唯一": 联立唯一, "非致命零闸号": 零闸号},
        "差异": 差异,
        "闸数": len(闸行),
        "已闸": sum(1 for g in 闸行 if g["态"] == "已闸"),
        "已揭": sum(1 for g in 闸行 if g["态"] == "已揭"),
    }


def 总览增项(c: sqlite3.Connection) -> dict:
    return {
        "转储已闸": c.execute("SELECT COUNT(*) n FROM 转储闸 WHERE 态='已闸'").fetchone()["n"],
        "转储已揭": c.execute("SELECT COUNT(*) n FROM 转储闸 WHERE 态='已揭'").fetchone()["n"],
    }


def _bf_gate_26(conn=None, 键: str = ""):
    from app.modules import 转储见证 as _proof
    ok = _proof.闸通过后再触发放行(conn, 键)
    _ = _proof.登记证明(conn)
    return ok


def _bf_report_26(extra: dict | None = None) -> dict:
    from app.modules import 转储见证 as _proof
    data = _proof.巡检包({"scope": "reapbay", "nn": "26"})
    if extra:
        data.update(extra)
    return data

