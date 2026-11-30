"""核心转储闸 · 同票闸证臂 测试册。

覆盖：中止/异常终止两册致命对照、非致命对照、错码无闸标、揭闸整拒、
半截退出与拉起禁残行、退出收割同窗失败闭、邻程塞证、非致命误标、
夹具双匣（闸证同票匣 / 字段缺口匣）、载荷相对名、闸号账号分列回跳。
"""

import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest


os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-")

from app import seed
from app.db import 连接, 预置目录
from app.modules import 核心转储闸, 进程信号收尸


def 载荷哈希(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:8]


class T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    

    def test_中止册_致命退出同票落闸(self):
        c = 连接()
        进程信号收尸.登记进程(c, "810", "中止工", "1")
        sig = 进程信号收尸.投递信号(c, "810", "SIGABRT")
        r = 核心转储闸.标记致命退出(c, "810", "SIGABRT", 载荷名="core.810", 载荷="ABORT-CORE")
        self.assertEqual(r["信号类"], "中止")
        self.assertEqual(r["退出码"], 128 + 6)
        
        退 = c.execute("SELECT * FROM 退出账 WHERE 进程号='810'").fetchone()
        self.assertEqual(退["信号名"], "SIGABRT")
        self.assertEqual(退["账号"], r["账号"])
        q = c.execute("SELECT * FROM 收割队列 WHERE 僵尸进程号='810' AND 状态='待收'").fetchone()
        self.assertIsNotNone(q)
        g = c.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (r["闸号"],)).fetchone()
        self.assertEqual(g["态"], "已闸")
        self.assertEqual(g["账号"], r["账号"])
        
        self.assertEqual(g["载荷摘要"], 载荷哈希("ABORT-CORE"))
        self.assertEqual(len(g["载荷摘要"]), 8)
        self.assertEqual(
            g["核对位"],
            核心转储闸.算核对位(g["闸号"], "810", g["账号"], "SIGABRT", g["载荷摘要"]),
        )
        
        rd = 核心转储闸.读口(c, "810")
        self.assertTrue(rd["闸证有无"])
        self.assertEqual(rd["转储态"], "已转储")
        self.assertTrue(rd["已转储灯"])
        self.assertEqual(rd["退出宣称"], "完成")
        self.assertEqual(rd["闸号"], r["闸号"])
        self.assertEqual(rd["信号摘要"]["令号"], sig["令号"])
        self.assertEqual(rd["信号摘要"]["信号名"], "SIGABRT")
        self.assertEqual(rd["核对位"], g["核对位"])
        self.assertTrue(核心转储闸.校核(c)["valid"])
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])
        c.close()

    def test_异常终止册_致命退出同票落闸(self):
        c = 连接()
        进程信号收尸.登记进程(c, "811", "越界工", "1")
        进程信号收尸.投递信号(c, "811", "SIGSEGV")
        r = 核心转储闸.标记致命退出(c, "811", "SIGSEGV", 载荷名="core.811")
        self.assertEqual(r["信号类"], "异常终止")
        self.assertEqual(r["退出码"], 128 + 11)
        rd = 核心转储闸.读口(c, "811")
        self.assertTrue(rd["闸证有无"])
        self.assertEqual(rd["退出宣称"], "完成")
        self.assertEqual(len(rd["载荷摘要"]), 8)
        self.assertTrue(核心转储闸.校核(c)["valid"])
        c.close()

    

    def test_非致命对照_零闸号(self):
        c = 连接()
        进程信号收尸.登记进程(c, "820", "善终工", "1")
        进程信号收尸.投递信号(c, "820", "SIGTERM")
        进程信号收尸.标记退出(c, "820", 0)
        rd = 核心转储闸.读口(c, "820")
        self.assertFalse(rd["闸证有无"])
        self.assertFalse(rd["已转储灯"])
        self.assertEqual(rd["退出宣称"], "无")
        self.assertEqual(rd["转储态"], "未转储")
        self.assertIsNone(rd["闸号"])
        self.assertEqual(核心转储闸.转储湾(c), [])
        v = 核心转储闸.校核(c)
        self.assertTrue(v["valid"])
        self.assertTrue(v["指纹"]["非致命零闸号"])
        c.close()

    def test_错码退出_无闸标(self):
        c = 连接()
        进程信号收尸.登记进程(c, "821", "错码工", "1")
        进程信号收尸.标记退出(c, "821", 3)
        rd = 核心转储闸.读口(c, "821")
        self.assertFalse(rd["闸证有无"])
        self.assertFalse(rd["已转储灯"])
        self.assertIsNone(rd["闸号"])
        视图 = 核心转储闸.退出账视图(c)
        self.assertEqual(视图[0]["转储宣称"], "无")
        self.assertIsNone(视图[0]["闸号"])
        self.assertTrue(核心转储闸.校核(c)["valid"])
        c.close()

    def test_非致命信号_拒入闸(self):
        c = 连接()
        进程信号收尸.登记进程(c, "826", "普信工", "1")
        with self.assertRaises(进程信号收尸.收尸异常):
            核心转储闸.标记致命退出(c, "826", "SIGTERM")
        with self.assertRaises(进程信号收尸.收尸异常):
            核心转储闸.标记致命退出(c, "826", "SIGKILL")
        self.assertEqual(核心转储闸.转储湾(c), [])
        c.close()

    

    def test_揭闸后再读_灯灭宣称整拒(self):
        c = 连接()
        进程信号收尸.登记进程(c, "822", "揭闸工", "1")
        进程信号收尸.投递信号(c, "822", "SIGSEGV")
        r = 核心转储闸.标记致命退出(c, "822", "SIGSEGV", 载荷名="core.822")
        self.assertTrue(核心转储闸.读口(c, "822")["已转储灯"])
        核心转储闸.揭闸(c, r["闸号"])
        rd = 核心转储闸.读口(c, "822")
        
        self.assertFalse(rd["已转储灯"])
        self.assertEqual(rd["退出宣称"], "整拒")
        self.assertFalse(rd["闸证有无"])
        self.assertEqual(rd["转储态"], "已揭拒")
        self.assertIsNone(rd["闸号"])
        
        视图 = 核心转储闸.退出账视图(c)
        self.assertEqual(视图[0]["转储宣称"], "整拒")
        self.assertIsNone(视图[0]["闸号"])
        
        v = 核心转储闸.校核(c)
        self.assertFalse(v["valid"])
        类集 = {d["类"] for d in v["差异"]}
        self.assertIn("转储无闸标", 类集)
        
        g = c.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (r["闸号"],)).fetchone()
        self.assertEqual(g["态"], "已揭")
        c.close()

    

    def test_半截退出_事务回滚不留闸证半行(self):
        c = 连接()
        进程信号收尸.登记进程(c, "830", "半截工", "1")
        with self.assertRaises(RuntimeError):
            with 进程信号收尸.事务(c):
                c.execute(
                    "INSERT INTO 转储闸(闸号,进程号,账号,信号名,信号类,态,载荷名,载荷摘要,核对位,落闸时) "
                    "VALUES('GT-half','830','EX-half','SIGSEGV','异常终止','已闸','core.830','xxxxxxxx','yyyyyyyy','2026-01-01T00:00:00Z')"
                )
                raise RuntimeError("模拟半截崩溃")
        self.assertEqual(核心转储闸.转储湾(c), [])
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0)
        self.assertTrue(核心转储闸.校核(c)["valid"])
        c.close()

    def test_占坑未提交_拉起后禁残行(self):
        c1 = 连接()
        进程信号收尸.登记进程(c1, "831", "占坑工", "1")
        c1.execute("BEGIN IMMEDIATE")
        c1.execute(
            "INSERT INTO 转储闸(闸号,进程号,账号,信号名,信号类,态,载荷名,载荷摘要,核对位,落闸时) "
            "VALUES('GT-occupy','831','EX-occupy','SIGSEGV','异常终止','已闸','core.831','xxxxxxxx','yyyyyyyy','2026-01-01T00:00:00Z')"
        )
        c1.close()  
        c2 = 连接()
        self.assertEqual(核心转储闸.转储湾(c2), [])
        self.assertEqual(c2.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0)
        self.assertTrue(核心转储闸.校核(c2)["valid"])
        c2.close()

    

    def test_退出收割同窗_失败闭(self):
        c = 连接()
        进程信号收尸.登记进程(c, "840", "同窗工", "1")
        c.close()
        栏 = threading.Barrier(2)
        果 = {}

        def 退():
            c1 = 连接()
            try:
                栏.wait()
                果["退"] = ("ok", 核心转储闸.标记致命退出(c1, "840", "SIGSEGV"))
            except Exception as e:  
                果["退"] = ("err", e)
            finally:
                c1.close()

        def 收():
            c2 = 连接()
            try:
                栏.wait()
                果["收"] = ("ok", 进程信号收尸.收割僵尸(c2, "840"))
            except Exception as e:  
                果["收"] = ("err", e)
            finally:
                c2.close()

        t1, t2 = threading.Thread(target=退), threading.Thread(target=收)
        t1.start(), t2.start()
        t1.join(), t2.join()
        
        self.assertEqual(果["退"][0], "ok", f"退出侧异常: {果['退']}")
        if 果["收"][0] == "err":
            self.assertIsInstance(果["收"][1], 进程信号收尸.收尸异常)
        c = 连接()
        闸数 = c.execute("SELECT COUNT(*) n FROM 转储闸 WHERE 进程号='840'").fetchone()["n"]
        退数 = c.execute("SELECT COUNT(*) n FROM 退出账 WHERE 进程号='840' AND 信号名!=''").fetchone()["n"]
        self.assertEqual(闸数, 1)
        self.assertEqual(退数, 1)
        self.assertTrue(核心转储闸.校核(c)["valid"])
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])
        c.close()

    def test_退出收割交错_顺序失败闭(self):
        c = 连接()
        进程信号收尸.登记进程(c, "841", "交错工", "1")
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.收割僵尸(c, "841")  
        核心转储闸.标记致命退出(c, "841", "SIGABRT")
        with self.assertRaises(进程信号收尸.收尸异常):
            核心转储闸.标记致命退出(c, "841", "SIGABRT")  
        进程信号收尸.收割僵尸(c, "841")
        with self.assertRaises(进程信号收尸.收尸异常):
            核心转储闸.标记致命退出(c, "841", "SIGABRT")  
        with self.assertRaises(进程信号收尸.收尸异常):
            进程信号收尸.收割僵尸(c, "841")  
        self.assertTrue(核心转储闸.校核(c)["valid"])
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])
        c.close()

    

    def test_邻程塞证_本进程宣称停在揭闸前(self):
        c = 连接()
        进程信号收尸.登记进程(c, "850", "邻甲", "1")
        进程信号收尸.登记进程(c, "851", "邻乙", "1")
        r = 核心转储闸.标记致命退出(c, "850", "SIGSEGV", 载荷名="core.850")
        
        假闸号 = "GT-stuffed01"
        核对 = 核心转储闸.算核对位(假闸号, "851", r["账号"], "SIGSEGV", "deadbeef")
        c.execute(
            "INSERT INTO 转储闸(闸号,进程号,账号,信号名,信号类,态,载荷名,载荷摘要,核对位,落闸时) "
            "VALUES(?,?,?,?,?,'已闸',?,?,?,?)",
            (假闸号, "851", r["账号"], "SIGSEGV", "异常终止", "core.851", "deadbeef", 核对, "2026-01-01T00:00:00Z"),
        )
        c.commit()
        rd = 核心转储闸.读口(c, "851")
        self.assertFalse(rd["闸证有无"])
        self.assertFalse(rd["已转储灯"])  
        self.assertEqual(rd["退出宣称"], "无")
        self.assertIsNone(rd["闸号"])
        v = 核心转储闸.校核(c)
        self.assertFalse(v["valid"])
        self.assertIn("邻程塞证", {d["类"] for d in v["差异"]})
        c.close()

    def test_非致命误标_闸号必须空(self):
        c = 连接()
        进程信号收尸.登记进程(c, "852", "误标工", "1")
        进程信号收尸.标记退出(c, "852", 0)
        账号 = c.execute("SELECT 账号 FROM 退出账 WHERE 进程号='852'").fetchone()["账号"]
        假闸号 = "GT-mismark01"
        核对 = 核心转储闸.算核对位(假闸号, "852", 账号, "SIGTERM", "cafebabe")
        c.execute(
            "INSERT INTO 转储闸(闸号,进程号,账号,信号名,信号类,态,载荷名,载荷摘要,核对位,落闸时) "
            "VALUES(?,?,?,?,?,'已闸',?,?,?,?)",
            (假闸号, "852", 账号, "SIGTERM", "异常终止", "core.852", "cafebabe", 核对, "2026-01-01T00:00:00Z"),
        )
        c.commit()
        rd = 核心转储闸.读口(c, "852")
        self.assertFalse(rd["闸证有无"])
        self.assertFalse(rd["已转储灯"])
        self.assertIsNone(rd["闸号"])  
        视图 = 核心转储闸.退出账视图(c)
        self.assertIsNone(视图[0]["闸号"])
        self.assertFalse(视图[0]["已转储灯"])
        v = 核心转储闸.校核(c)
        self.assertFalse(v["valid"])
        self.assertFalse(v["指纹"]["非致命零闸号"])
        self.assertIn("非致命误标", {d["类"] for d in v["差异"]})
        c.close()

    

    def test_载荷名_禁绝对路径只许相对名(self):
        c = 连接()
        进程信号收尸.登记进程(c, "860", "路径工", "1")
        for bad in ("/tmp/core", "../core", "a/core", "core..x", "~core", "c:core"):
            with self.assertRaises(进程信号收尸.收尸异常, msg=f"应拒: {bad!r}"):
                核心转储闸.标记致命退出(c, "860", "SIGSEGV", 载荷名=bad)
        with self.assertRaises(进程信号收尸.收尸异常):
            核心转储闸.校验相对名("")
        r = 核心转储闸.标记致命退出(c, "860", "SIGSEGV", 载荷名="core.860")
        self.assertEqual(r["载荷名"], "core.860")
        for row in 核心转储闸.转储湾(c):
            self.assertNotIn("/", row["载荷名"])
            self.assertNotIn("\\", row["载荷名"])
        c.close()

    def test_闸号账号分列_收尸验回溯同向(self):
        c = 连接()
        进程信号收尸.登记进程(c, "861", "回跳工", "1")
        r = 核心转储闸.标记致命退出(c, "861", "SIGSEGV")
        湾 = 核心转储闸.转储湾(c)
        self.assertEqual(len(湾), 1)
        self.assertTrue(湾[0]["闸号"].startswith("GT-"))
        self.assertTrue(湾[0]["账号"].startswith("EX-"))
        self.assertNotEqual(湾[0]["闸号"], 湾[0]["账号"])
        
        视图 = 核心转储闸.退出账视图(c)
        self.assertEqual(视图[0]["闸号"], 湾[0]["闸号"])
        self.assertEqual(视图[0]["账号"], 湾[0]["账号"])
        self.assertEqual(视图[0]["转储宣称"], "完成")
        
        self.assertTrue(核心转储闸.校核(c)["valid"])
        c.close()

    

    def test_夹具_闸证同票匣_正例落闸后再核(self):
        匣 = json.loads((预置目录 / "闸证同票匣.json").read_text(encoding="utf-8"))
        self.assertEqual(匣["臂"], "同票闸证臂")
        c = 连接()
        for 例 in 匣["正例"]:
            pid = 例["进程号"]
            进程信号收尸.登记进程(c, pid, 例["名"], "1")
            进程信号收尸.投递信号(c, pid, 例["信号名"])
            核心转储闸.标记致命退出(c, pid, 例["信号名"], 载荷名=例["载荷名"])
            rd = 核心转储闸.读口(c, pid)
            期 = 例["期望"]
            self.assertEqual(rd["闸证有无"], 期["闸证有无"], f"{例['册']} 闸证有无")
            self.assertEqual(rd["已转储灯"], 期["已转储灯"], f"{例['册']} 已转储灯")
            self.assertEqual(rd["退出宣称"], 期["退出宣称"], f"{例['册']} 退出宣称")
            self.assertEqual(rd["转储态"], 期["转储态"], f"{例['册']} 转储态")
            self.assertEqual(len(rd["载荷摘要"]), 期["摘要长"], f"{例['册']} 摘要长")
        self.assertTrue(核心转储闸.校核(c)["valid"])
        c.close()

    def test_夹具_字段缺口匣_负例按臂收口(self):
        匣 = json.loads((预置目录 / "字段缺口匣.json").read_text(encoding="utf-8"))
        self.assertEqual(匣["臂"], "同票闸证臂")
        c = 连接()
        for 例 in 匣["负例"]:
            pid = 例["进程号"]
            进程信号收尸.登记进程(c, pid, 例["名"], "1")
            if 例["方式"] == "普通退出":
                if 例.get("信号名"):
                    进程信号收尸.投递信号(c, pid, 例["信号名"])
                进程信号收尸.标记退出(c, pid, 例["退出码"])
            elif 例["方式"] == "致命后揭闸":
                进程信号收尸.投递信号(c, pid, 例["信号名"])
                r = 核心转储闸.标记致命退出(c, pid, 例["信号名"], 载荷名=例["载荷名"])
                核心转储闸.揭闸(c, r["闸号"])
            else:
                self.fail(f"未知方式: {例['方式']}")
            rd = 核心转储闸.读口(c, pid)
            期 = 例["期望"]
            self.assertEqual(rd["闸证有无"], 期["闸证有无"], f"{例['册']} 闸证有无")
            self.assertEqual(rd["已转储灯"], 期["已转储灯"], f"{例['册']} 已转储灯")
            self.assertEqual(rd["退出宣称"], 期["退出宣称"], f"{例['册']} 退出宣称")
            self.assertEqual(rd["转储态"], 期["转储态"], f"{例['册']} 转储态")
            self.assertEqual(rd["闸号"], 期["闸号"], f"{例['册']} 闸号")
        c.close()


if __name__ == "__main__":
    unittest.main()
