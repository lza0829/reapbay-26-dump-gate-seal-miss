import sqlite3
from datetime import datetime, timezone

from app.db import 连接
from app.modules import 核心转储闸, 进程信号收尸, 转储见证

STUBS = [
    "信号掩码继承",
    "组信号广播",
    "停止态续投",
    "等待半截收割",
    "僵尸挂账",
    "孤儿过继撕裂",
    "会话领袖信号",
    "管道关闭投递",
    "闹钟定时投递",
    "优先级抢投",
    "双亲争收",
    "进程组杀令",
    "忽略信号审计",
    "双分叉落账",
    "僵尸容量闸",
    "过继到哨兵",
    "信号队列溢出",
]

建表 = """
CREATE TABLE IF NOT EXISTS 转储见证表 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  见证号 TEXT NOT NULL UNIQUE DEFAULT '',
  闸号 TEXT NOT NULL DEFAULT '',
  进程号 TEXT NOT NULL DEFAULT '',
  信号名 TEXT NOT NULL DEFAULT '',
  转储指纹 TEXT NOT NULL DEFAULT '',
  落盘字节 INTEGER NOT NULL DEFAULT 0,
  正式区路径 TEXT NOT NULL DEFAULT '',
  状态 TEXT NOT NULL DEFAULT '生效',
  见证时 TEXT NOT NULL DEFAULT '',
  核对号 TEXT NOT NULL DEFAULT '',
  时刻 TEXT NOT NULL DEFAULT '',
  载荷 TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS 进程树 (
  进程号 TEXT PRIMARY KEY,
  父进程号 TEXT NOT NULL DEFAULT '',
  名 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '运行',
  信号掩码 TEXT NOT NULL DEFAULT '',
  入树时 TEXT NOT NULL,
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 信号廊 (
  令号 TEXT PRIMARY KEY,
  目标进程号 TEXT NOT NULL,
  信号名 TEXT NOT NULL,
  状态 TEXT NOT NULL DEFAULT '在途',
  投递时 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 退出账 (
  账号 TEXT PRIMARY KEY,
  进程号 TEXT NOT NULL,
  退出码 INTEGER NOT NULL,
  退出时 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT '',
  信号名 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 收尸账 (
  收号 TEXT PRIMARY KEY,
  僵尸进程号 TEXT NOT NULL,
  收割方 TEXT NOT NULL,
  收割时 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  状态 TEXT NOT NULL DEFAULT '空桩'
);
"""


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 迁移(c) -> None:
    """旧库补列：退出账.信号名（非致命恒空串，致命退出由核心转储闸同票写入）。"""
    列 = [r["name"] for r in c.execute("PRAGMA table_info(退出账)").fetchall()]
    if "信号名" not in 列:
        c.execute("ALTER TABLE 退出账 ADD COLUMN 信号名 TEXT NOT NULL DEFAULT ''")


def 初始化库() -> None:
    c = 连接()
    c.executescript(建表)
    迁移(c)
    进程信号收尸.初始化(c)
    核心转储闸.初始化(c)
    转储见证.初始化(c)
    for 名 in STUBS:
        c.execute("INSERT OR IGNORE INTO 空桩(名,状态) VALUES(?, '空桩')", (名,))
    c.execute("DELETE FROM 空桩 WHERE 名='核心转储闸'")
    c.commit()
    c.close()


def 演示复位(c) -> dict:
    from app.modules import 核心转储闸

    c.executescript(建表)
    进程信号收尸.初始化(c)
    核心转储闸.初始化(c)
    转储见证.初始化(c)
    迁移(c)
    if c.in_transaction:
        c.commit()
    for t in ("收尸账", "收割队列", "退出账", "信号廊", "转储闸", "转储见证表"):
        try:
            c.execute(f"DELETE FROM {t}")
        except sqlite3.OperationalError:
            pass
    c.execute("DELETE FROM 进程树 WHERE 进程号 != '1'")
    c.execute(
        "UPDATE 进程树 SET 态='运行', 父进程号='', 更新时=? WHERE 进程号='1'",
        (现在(),),
    )
    for 名 in STUBS:
        c.execute("INSERT OR IGNORE INTO 空桩(名,状态) VALUES(?, '空桩')", (名,))
    c.commit()
    # 正式根/临时根落盘字节随复位清走，防止旧轮次文件冒充本轮转储。
    for 根 in (转储见证.转正根(), 转储见证.转临根()):
        for f in 根.iterdir():
            if f.is_file():
                f.unlink()
    return {"ok": True}

