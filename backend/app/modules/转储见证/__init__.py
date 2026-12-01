"""转储见证 —— 口径：同票转储见证臂（唯一臂，不与缺口假转储并行）。

只焊一件事：核心转储闸「对外通过之后」的再触发，必须核见见证。
闸基座（核心转储闸模块）口径不动；见证空着时，闸派生灯残绿与未落盘可以并存，
本模块不追认、不代亮；一旦触达再触发，无见证不得假转储，转储徽只由本臂派生。

硬约束：
1. 正式落盘根「转正根」、临时根「转临根」分根，跨根命中或只命中临时根即假转储；
2. 转储指纹取正式区文件头八位字节（hex 十六位），禁止用徽色/摘要代替指纹；
3. 见证号前缀「转证-」，一张闸票至多一条生效见证，见证只准一侧，两侧都留即破；
4. 再触发整票跟见证：同票复用同一见证号；无生效见证才同票新焊，焊法为
   临时区落字节 → os.replace 进正式区 → 同事务落库，半截掐断拉起回闸刚通过水位；
5. 改闸入口与再触发入口拆开；改闸同事务作废旧见证，复用旧号回包锁死「转储见证空」；
6. 并发互斥：进程内锁非阻塞抢入 + BEGIN IMMEDIATE 串行，对撞整票撤、失败闭；
7. 邻进程见证贴甲、手改转储指纹、腰斩见证、临时区冒充，核证一律灭徽整拒。
"""

from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from pathlib import Path

from app.db import 数据目录
from app.modules.进程信号收尸 import 事务, 收尸异常, 现在

__all__ = [
    "启用",
    "名",
    "口径名",
    "见证前缀",
    "正式根名",
    "临时根名",
    "初始化",
    "复位",
    "转正根",
    "转临根",
    "算转储指纹",
    "算核对号",
    "再触发",
    "改闸揭闸",
    "作废闸见证",
    "核证",
    "查现场",
    "转储页增项",
    "读口增项",
    "校核",
]

启用 = True
名 = "转储见证"
口径名 = "同票转储见证臂"

见证前缀 = "转证-"
正式根名 = "转正根"
临时根名 = "转临根"

_生效 = "生效"
_作废 = "已作废"

# 进程内互斥：再触发/改闸对撞时，败侧非阻塞失败闭，不许交错半票。
_票锁 = threading.Lock()


def 转正根() -> Path:
    p = 数据目录 / 正式根名
    p.mkdir(parents=True, exist_ok=True)
    return p


def 转临根() -> Path:
    p = 数据目录 / 临时根名
    p.mkdir(parents=True, exist_ok=True)
    return p


def 初始化(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 转储见证表 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "见证号 TEXT NOT NULL UNIQUE, "
        "闸号 TEXT NOT NULL, "
        "进程号 TEXT NOT NULL, "
        "信号名 TEXT NOT NULL DEFAULT '', "
        "转储指纹 TEXT NOT NULL DEFAULT '', "
        "落盘字节 INTEGER NOT NULL DEFAULT 0, "
        "正式区路径 TEXT NOT NULL DEFAULT '', "
        "状态 TEXT NOT NULL DEFAULT '生效', "
        "见证时 TEXT NOT NULL DEFAULT '', "
        "核对号 TEXT NOT NULL DEFAULT '', "
        "时刻 TEXT NOT NULL DEFAULT '', "
        "载荷 TEXT NOT NULL DEFAULT '{}')"
    )
    # 旧库补列（初始快照里的见证表只有五列）。
    既有 = {r["name"] for r in conn.execute("PRAGMA table_info(转储见证表)").fetchall()}
    补列 = [
        ("见证号", "TEXT NOT NULL DEFAULT ''"),
        ("闸号", "TEXT NOT NULL DEFAULT ''"),
        ("进程号", "TEXT NOT NULL DEFAULT ''"),
        ("信号名", "TEXT NOT NULL DEFAULT ''"),
        ("转储指纹", "TEXT NOT NULL DEFAULT ''"),
        ("落盘字节", "INTEGER NOT NULL DEFAULT 0"),
        ("正式区路径", "TEXT NOT NULL DEFAULT ''"),
        ("状态", "TEXT NOT NULL DEFAULT '生效'"),
        ("见证时", "TEXT NOT NULL DEFAULT ''"),
        ("核对号", "TEXT NOT NULL DEFAULT ''"),
    ]
    for 列, 声明 in 补列:
        if 列 not in 既有:
            conn.execute(f"ALTER TABLE 转储见证表 ADD COLUMN {列} {声明}")
    # 一张闸票至多一条生效见证：两侧都留即破，由库级索引锁死。
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_见证_一票一证 "
        "ON 转储见证表(闸号) WHERE 状态='生效'"
    )
    conn.commit()


def 复位(conn: sqlite3.Connection) -> None:
    """演示/测试复位：见证表清空，正式根与临时根落盘字节一并清走。"""
    conn.execute("DELETE FROM 转储见证表")
    conn.commit()
    for 根 in (转正根(), 转临根()):
        for f in 根.iterdir():
            if f.is_file():
                f.unlink()


def 算转储指纹(字节: bytes) -> str:
    """转储指纹 = 落盘字节前八位的 hex（共十六位）；不足八位按假转储拒。"""
    if len(字节) < 8:
        raise 收尸异常("落盘不足八位，取不出转储指纹，按假转储拒")
    return 字节[:8].hex()


def 算核对号(见证号: str, 闸号: str, 进程号: str, 转储指纹: str, 正式区路径: str) -> str:
    """核对号：见证号|闸号|进程号|转储指纹|正式区路径 联立哈希前八位。"""
    import hashlib

    原 = "|".join([见证号, 闸号, 进程号, 转储指纹, 正式区路径])
    return hashlib.sha256(原.encode("utf-8")).hexdigest()[:8]


def _正式文件(路径摘要: str) -> Path:
    """只认转正根：相对摘要解析后必须仍落在正式根内，跨根即假转储。"""
    if not 路径摘要 or 路径摘要.startswith(("/", "\\")):
        raise 收尸异常(f"正式区路径 {路径摘要!r} 越界，按假转储拒")
    部件 = 路径摘要.split("/")
    if len(部件) != 2 or 部件[0] != 正式根名:
        raise 收尸异常(f"正式区路径 {路径摘要!r} 越界，按假转储拒")
    名 = 部件[1]
    if not 名 or 名 in (".", "..") or "\\" in 名:
        raise 收尸异常(f"正式区路径 {路径摘要!r} 越界，按假转储拒")
    根 = 转正根().resolve()
    p = (根 / 名).resolve()
    if p.parent != 根:
        raise 收尸异常("正式区路径跨根，按假转储拒")
    return p


def _读正式头(路径摘要: str) -> bytes | None:
    p = _正式文件(路径摘要)
    if not p.is_file():
        return None
    return p.read_bytes()


def _临时同名(路径摘要: str) -> bool:
    名 = Path(路径摘要).name
    return bool(名) and (转临根() / 名).is_file()


def _信号摘要(conn: sqlite3.Connection, 进程号: str, 信号名: str) -> dict | None:
    if not 信号名:
        return None
    s = conn.execute(
        "SELECT * FROM 信号廊 WHERE 目标进程号=? AND 信号名=? "
        "ORDER BY 投递时 DESC, 令号 DESC LIMIT 1",
        (进程号, 信号名),
    ).fetchone()
    if s is None:
        return None
    return {"令号": s["令号"], "信号名": s["信号名"], "状态": s["状态"], "投递时": s["投递时"]}


def _核见证行(conn: sqlite3.Connection, w: sqlite3.Row | dict | None) -> tuple[bool, str]:
    """核一条见证：闸票同向且已闸、正式区文件在、头八位与指纹相符。返回(是否成立, 缘由)。"""
    if w is None:
        return False, "无见证"
    if w["状态"] != _生效:
        return False, f"见证已{w['状态']}"
    g = conn.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (w["闸号"],)).fetchone()
    if g is None:
        return False, "见证无闸"
    if g["态"] != "已闸":
        return False, "闸已改，见证先消化"
    if g["进程号"] != w["进程号"]:
        return False, "邻程贴证"
    # 落盘文件名与闸号/进程号/见证号绑定，堵甲乙互贴证借正式区路径过票。
    期望名 = f"{g['闸号']}-{w['进程号']}-{w['见证号']}.core"
    from pathlib import Path as _P

    if _P(w["正式区路径"]).name != 期望名:
        return False, "见证票与落盘名不符（疑似互贴证）"
    try:
        字节 = _读正式头(w["正式区路径"])
    except 收尸异常 as e:
        return False, str(e)
    if 字节 is None:
        return False, "腰斩见证：正式区无落盘"
    if len(字节) < 8:
        return False, "落盘不足八位"
    if 字节[:8].hex() != w["转储指纹"]:
        return False, "转储指纹被手改"
    return True, ""


def _空包(进程号: str, 闸号: str | None, 态: str) -> dict:
    """错码/无票/改闸回包：转储见证空，与见证有无同向。"""
    return {
        "进程号": 进程号,
        "闸号": 闸号,
        "见证号": "",
        "见证有无": False,
        "转储徽": False,
        "转储指纹": "",
        "落盘字节": 0,
        "正式落盘": False,
        "临时区命中": False,
        "正式区路径摘要": "",
        "核对号": "",
        "见证时": "",
        "信号摘要": None,
        "转储态": 态,
    }


def 核证(conn: sqlite3.Connection, 进程号: str) -> dict:
    """核证交回：进程号、转储指纹、见证有无、转储徽、核对号。徽只跟本臂，不跟闸灯。"""
    g = conn.execute(
        "SELECT * FROM 转储闸 WHERE 进程号=? ORDER BY 落闸时 DESC, 闸号 DESC LIMIT 1",
        (进程号,),
    ).fetchone()
    if g is None:
        return _空包(进程号, None, "无闸")
    w = conn.execute(
        "SELECT * FROM 转储见证表 WHERE 闸号=? AND 状态='生效' ORDER BY 编号 DESC LIMIT 1",
        (g["闸号"],),
    ).fetchone()
    if w is None:
        包 = _空包(进程号, g["闸号"], "待见证" if g["态"] == "已闸" else "闸已揭见证空")
        包["信号摘要"] = _信号摘要(conn, 进程号, g["信号名"])
        return 包
    成立, 缘由 = _核见证行(conn, w)
    临 = _临时同名(w["正式区路径"])
    包 = {
        "进程号": 进程号,
        "闸号": g["闸号"],
        "见证号": w["见证号"] if 成立 else "",
        "见证有无": 成立,
        "转储徽": 成立,
        "转储指纹": w["转储指纹"] if 成立 else "",
        "落盘字节": w["落盘字节"] if 成立 else 0,
        "正式落盘": 成立,
        "临时区命中": 临,
        "正式区路径摘要": w["正式区路径"] if 成立 else "",
        "核对号": w["核对号"] if 成立 else "",
        "见证时": w["见证时"] if 成立 else "",
        "信号摘要": _信号摘要(conn, 进程号, g["信号名"]),
        "转储态": "已见证落盘" if 成立 else f"见证拒：{缘由}",
    }
    if 临 and 成立:
        # 正式区已落但临时区残留同名字节：标记临时命中，正式落盘仍以正式根为准。
        包["转储态"] = "已见证落盘（临时区残留）"
    return 包


def _取闸票(conn: sqlite3.Connection, 进程号: str, 闸号: str | None) -> sqlite3.Row:
    if 闸号:
        g = conn.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (闸号,)).fetchone()
        if g is None:
            raise 收尸异常(f"闸号 {闸号} 不存在：转储见证空")
        if g["进程号"] != 进程号:
            raise 收尸异常("闸号属邻进程，见证号禁映射邻进程：转储见证空")
    else:
        g = conn.execute(
            "SELECT * FROM 转储闸 WHERE 进程号=? ORDER BY 落闸时 DESC, 闸号 DESC LIMIT 1",
            (进程号,),
        ).fetchone()
        if g is None:
            raise 收尸异常(f"进程 {进程号} 无闸通过票，不得触发转储：转储见证空")
    if g["态"] != "已闸":
        raise 收尸异常(f"闸态={g['态']}，改闸须先消化见证，再触发整票撤：转储见证空")
    return g


def _作废旧证(conn: sqlite3.Connection, 见证号: str) -> None:
    """失效见证立即落账为作废：独立短事务，不随后续整票撤回滚回生效位。"""
    with 事务(conn):
        conn.execute(
            "UPDATE 转储见证表 SET 状态=? WHERE 见证号=? AND 状态='生效'",
            (_作废, 见证号),
        )


def 再触发(conn: sqlite3.Connection, 进程号: str, 闸号: str | None = None, 见证号: str | None = None) -> dict:
    """闸对外通过后的再触发：整票跟见证；无见证不得假转储，转储徽只由本臂点亮。"""
    if not _票锁.acquire(blocking=False):
        raise 收尸异常("再触发对撞，并发互斥整票撤：转储见证空")
    try:
        # 第一段：闸票与既有见证核验。失效见证在独立短事务里作废落账，
        # 随后整票撤不会把它回滚回生效位（回闸刚通过水位：无生效见证）。
        try:
            g = _取闸票(conn, 进程号, 闸号)
        except sqlite3.OperationalError as e:
            raise 收尸异常(f"再触发与改闸交错，库级互斥整票撤：{e}") from e

        if 见证号 is not None:
            w = conn.execute(
                "SELECT * FROM 转储见证表 WHERE 见证号=?", (见证号,)
            ).fetchone()
            if w is None:
                raise 收尸异常(f"见证号 {见证号} 不存在：转储见证空")
            if w["进程号"] != 进程号 or w["闸号"] != g["闸号"]:
                raise 收尸异常("见证号禁映射邻进程，串号停：转储见证空")
            if w["状态"] != _生效:
                raise 收尸异常("旧见证号已整包作废，复用回包锁死：转储见证空")
            成立, 缘由 = _核见证行(conn, w)
            if not 成立:
                _作废旧证(conn, w["见证号"])
                raise 收尸异常(f"再触发核见证失败（{缘由}），冻假转储灯：转储见证空")
            return 核证(conn, 进程号)

        w = conn.execute(
            "SELECT * FROM 转储见证表 WHERE 闸号=? AND 状态='生效' ORDER BY 编号 DESC LIMIT 1",
            (g["闸号"],),
        ).fetchone()
        if w is not None:
            # 同票二次触发：整票跟见证，见证不过即失败闭。
            成立, 缘由 = _核见证行(conn, w)
            if not 成立:
                _作废旧证(conn, w["见证号"])
                raise 收尸异常(f"再触发核见证失败（{缘由}），冻假转储灯：转储见证空")
            包 = 核证(conn, 进程号)
            包["同票"] = True
            return 包

        # 第二段：无生效见证，同票新焊。临时区落字节 → 换进正式区 → 同事务落库，
        # BEGIN IMMEDIATE 串行；事务回滚则只留无主落盘，校核报无主、徽不亮。
        try:
            with 事务(conn):
                ts = 现在()
                新见证号 = 见证前缀 + uuid.uuid4().hex
                载荷 = (
                    f"转储|{进程号}|{g['闸号']}|{g['信号名']}|{ts}|{uuid.uuid4().hex}\n"
                ).encode("utf-8")
                文件名 = f"{g['闸号']}-{进程号}-{新见证号}.core"
                临 = 转临根() / 文件名
                临.write_bytes(载荷)
                正 = 转正根() / 文件名
                os.replace(临, 正)
                落盘字节 = 正.read_bytes()
                指纹 = 算转储指纹(落盘字节)
                路径摘要 = f"{正式根名}/{文件名}"
                核对 = 算核对号(新见证号, g["闸号"], 进程号, 指纹, 路径摘要)
                conn.execute(
                    "INSERT INTO 转储见证表("
                    "见证号,闸号,进程号,信号名,转储指纹,落盘字节,正式区路径,状态,见证时,核对号,时刻,载荷"
                    ") VALUES(?,?,?,?,?,?,?, '生效', ?,?,?,?)",
                    (
                        新见证号,
                        g["闸号"],
                        进程号,
                        g["信号名"],
                        指纹,
                        len(落盘字节),
                        路径摘要,
                        ts,
                        核对,
                        ts,
                        f'{{"令号票":"{g["账号"]}"}}',
                    ),
                )
        except sqlite3.OperationalError as e:
            # BEGIN IMMEDIATE 串行败侧：整票撤，失败闭。
            raise 收尸异常(f"再触发与改闸交错，库级互斥整票撤：{e}") from e
        return 核证(conn, 进程号)
    finally:
        _票锁.release()


def 作废闸见证(conn: sqlite3.Connection, 闸号: str) -> int:
    """改闸连带：该闸旧见证整包作废，另领新票须闸重新通过。"""
    with 事务(conn):
        cur = conn.execute(
            "UPDATE 转储见证表 SET 状态=? WHERE 闸号=? AND 状态='生效'",
            (_作废, 闸号),
        )
        return cur.rowcount


def 改闸揭闸(conn: sqlite3.Connection, 闸号: str) -> dict:
    """改闸入口（与再触发入口拆开）：闸翻已揭 + 旧见证作废，同一事务失败闭。"""
    if not _票锁.acquire(blocking=False):
        raise 收尸异常("改闸与再触发对撞，并发互斥整票撤：转储见证空")
    try:
        ts = 现在()
        try:
            with 事务(conn):
                g = conn.execute(
                    "SELECT * FROM 转储闸 WHERE 闸号=?", (闸号,)
                ).fetchone()
                if g is None:
                    raise 收尸异常(f"闸号 {闸号} 不存在")
                if g["态"] != "已闸":
                    raise 收尸异常(f"闸态={g['态']} 不可改闸")
                conn.execute(
                    "UPDATE 转储闸 SET 态='已揭', 揭闸时=? WHERE 闸号=?",
                    (ts, 闸号),
                )
                conn.execute(
                    "UPDATE 转储见证表 SET 状态=? WHERE 闸号=? AND 状态='生效'",
                    (_作废, 闸号),
                )
        except sqlite3.OperationalError as e:
            raise 收尸异常(f"改闸交错，库级互斥整票撤：{e}") from e
        return {"ok": True, "闸号": 闸号, "态": "已揭", "转储见证空": True}
    finally:
        _票锁.release()


def 转储页增项(conn: sqlite3.Connection, 闸行: dict) -> dict:
    """转储页分格：闸票行 + 见证侧字段，指纹列与核证字段同名对齐。"""
    w = conn.execute(
        "SELECT * FROM 转储见证表 WHERE 闸号=? AND 状态='生效' ORDER BY 编号 DESC LIMIT 1",
        (闸行["闸号"],),
    ).fetchone()
    成立 = False
    缘由 = "无见证"
    if w is not None:
        成立, 缘由 = _核见证行(conn, w)
    if w is None:
        return {
            "见证号": "",
            "见证有无": False,
            "转储徽": False,
            "转储指纹": "",
            "落盘字节": 0,
            "正式落盘": False,
            "临时区命中": False,
            "正式区路径摘要": "",
            "核对号": "",
            "见证时": "",
            "见证态": "转储见证空",
        }
    return {
        "见证号": w["见证号"] if 成立 else "",
        "见证有无": 成立,
        "转储徽": 成立,
        "转储指纹": w["转储指纹"] if 成立 else "",
        "落盘字节": w["落盘字节"] if 成立 else 0,
        "正式落盘": 成立,
        "临时区命中": _临时同名(w["正式区路径"]),
        "正式区路径摘要": w["正式区路径"] if 成立 else "",
        "核对号": w["核对号"] if 成立 else "",
        "见证时": w["见证时"] if 成立 else "",
        "见证态": "生效" if 成立 else f"失效：{缘由}",
    }


def 读口增项(conn: sqlite3.Connection, 进程号: str) -> dict:
    """只读口增项：不动闸基座派生灯，另列转储徽/转储指纹/见证号/核对号。"""
    return 核证(conn, 进程号)


def 查现场(conn: sqlite3.Connection, 键: str | None = None) -> dict:
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM 转储见证表 ORDER BY 编号 DESC LIMIT 40"
        ).fetchall()
    ]
    if 键:
        rows = [r for r in rows if 键 in str(r.values())]
    焦点 = sorted({r["进程号"] for r in rows})
    核证列 = [核证(conn, pid) for pid in 焦点]
    return {
        "闸口": "闸通过后再触发",
        "臂": 口径名,
        "见证前缀": 见证前缀,
        "正式根": 正式根名,
        "临时根": 临时根名,
        "nn": "26",
        "kind": "dump-witness",
        "证明": rows,
        "核证": 核证列,
        "valid": all(x["见证有无"] for x in 核证列) if 核证列 else True,
    }


def 校核(conn: sqlite3.Connection) -> dict:
    """收尸验连带：见证逐条核、无主落盘、临时区冒充、邻程贴证、指纹手改。"""
    差异: list[dict] = []
    行 = [dict(r) for r in conn.execute("SELECT * FROM 转储见证表 ORDER BY 编号").fetchall()]
    生效数 = 0
    for w in 行:
        if w["状态"] != _生效:
            continue
        生效数 += 1
        成立, 缘由 = _核见证行(conn, w)
        if not 成立:
            差异.append(
                {
                    "类": "邻程贴证" if 缘由 == "邻程贴证" else "见证失效",
                    "见证号": w["见证号"],
                    "闸号": w["闸号"],
                    "进程号": w["进程号"],
                    "说明": 缘由,
                }
            )
        if _临时同名(w["正式区路径"]):
            差异.append(
                {
                    "类": "临时区冒充",
                    "见证号": w["见证号"],
                    "闸号": w["闸号"],
                    "进程号": w["进程号"],
                    "说明": "临时区命中同名字节，正式落盘只认转正根",
                }
            )
    # 正式区无主落盘：落盘已写、见证未提交/已作废（掐断拉起）即落此差异。
    在册 = {
        Path(w["正式区路径"]).name
        for w in 行
        if w["正式区路径"] and w["状态"] == _生效
    }
    for f in 转正根().iterdir():
        if f.is_file() and f.name not in 在册:
            差异.append(
                {
                    "类": "无主落盘",
                    "见证号": "",
                    "闸号": "",
                    "进程号": "",
                    "说明": f"正式区 {f.name} 无见证票，疑似落盘未提交掐断",
                }
            )
    # 临时区残留：只命中临时根一律假转储。
    临留 = [f.name for f in 转临根().iterdir() if f.is_file()]
    for 名 in 临留:
        差异.append(
            {
                "类": "临时区假转储",
                "见证号": "",
                "闸号": "",
                "进程号": "",
                "说明": f"临时区残留 {名}，跨根命中即假转储",
            }
        )
    return {
        "valid": not 差异,
        "口径": 口径名,
        "见证总数": len(行),
        "生效见证": 生效数,
        "作废见证": len(行) - 生效数,
        "差异": 差异,
    }
