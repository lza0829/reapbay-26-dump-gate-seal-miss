"""转储见证 · 同票转储见证臂 测试册（唯一臂，不与缺口假转储并行）。

成功走查名：闸通过后再触发；失败走查名：揭见证后再触发。
钉点：
- 闸通过后再触发必须核见见证；无见证不得假转储、不维持转储绿；
- 转储指纹取转正根文件头八位（hex 十六位），禁徽色代指纹；
- 转正根/转临根分根，跨根与临时区命中即假转储；
- 同票二次触发整票跟见证；邻进程串号停、互贴证停；
- 手改转储指纹整拒、腰斩见证回闸刚通过水位；
- 改闸入口与再触发入口拆开，旧见证号整包作废、复用锁死；
- 再触发对撞双线程整票撤；错码转储见证空。
"""

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path


os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-witness-")

from app import seed
from app.db import 连接, 预置目录, 数据目录
from app.modules import 核心转储闸, 进程信号收尸, 转储见证


def 转正根() -> Path:
    return 数据目录 / 转储见证.正式根名


def 转临根() -> Path:
    return 数据目录 / 转储见证.临时根名


class T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def _闸通过(self, pid: str = "910", sig: str = "SIGSEGV") -> dict:
        c = 连接()
        进程信号收尸.登记进程(c, pid, f"工{pid}", "1")
        进程信号收尸.投递信号(c, pid, sig)
        r = 核心转储闸.标记致命退出(c, pid, sig, 载荷名=f"core.{pid}")
        c.close()
        return r

    # —— 成功走查：闸通过后再触发 ——

    def test_成功走查_闸通过后再触发_同票焊见证落正式区(self):
        r = self._闸通过("910")
        c = 连接()
        # 闸刚通过、未再触发：见证空，闸基座派生灯残绿可以并存。
        空核 = 转储见证.核证(c, "910")
        self.assertFalse(空核["见证有无"])
        self.assertFalse(空核["转储徽"])
        self.assertEqual(空核["见证号"], "")
        self.assertEqual(空核["转储指纹"], "")
        self.assertEqual(空核["核对号"], "")
        self.assertEqual(空核["正式区路径摘要"], "")
        self.assertTrue(核心转储闸.读口(c, "910")["已转储灯"])  # 徽灭与闸灯残绿并存
        self.assertEqual(list(转正根().iterdir()), [])

        # 再触发：同票焊见证，正式区落盘。
        包 = 转储见证.再触发(c, "910")
        self.assertTrue(包["ok"] if "ok" in 包 else True)
        self.assertTrue(包["见证有无"])
        self.assertTrue(包["转储徽"])
        self.assertTrue(包["正式落盘"])
        self.assertFalse(包["临时区命中"])
        self.assertTrue(包["见证号"].startswith(转储见证.见证前缀))
        self.assertEqual(包["闸号"], r["闸号"])
        self.assertEqual(len(包["转储指纹"]), 16)  # 头八位字节 hex
        self.assertGreater(包["落盘字节"], 0)
        self.assertTrue(包["正式区路径摘要"].startswith(f"{转储见证.正式根名}/"))
        self.assertTrue(包["核对号"])
        self.assertTrue(包["见证时"])

        # 断言：转储指纹与转正根落盘字节头八位对拍；只认转正根。
        文件 = 转正根() / Path(包["正式区路径摘要"]).name
        self.assertTrue(文件.is_file())
        self.assertEqual(文件.read_bytes()[:8].hex(), 包["转储指纹"])
        self.assertEqual(list(转临根().iterdir()), [])

        # 同票二次触发：整票跟见证，见证号不变，不双写。
        号 = 包["见证号"]
        包2 = 转储见证.再触发(c, "910")
        self.assertTrue(包2["同票"])
        self.assertEqual(包2["见证号"], 号)
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 转储见证表 WHERE 状态='生效'").fetchone()["n"], 1
        )
        self.assertTrue(转储见证.校核(c)["valid"])
        c.close()

    def test_成功夹具_闸转_指纹快照入夹且与文件头对拍(self):
        匣 = json.loads((预置目录 / "bf26_闸转夹具.json").read_text(encoding="utf-8"))
        self.assertEqual(匣["后缀"], "闸转")
        self.assertEqual(匣["根"], 转储见证.正式根名)
        c = 连接()
        for 例 in 匣["例"]:
            pid = 例["进程号"]
            进程信号收尸.登记进程(c, pid, f"夹工{pid}", "1")
            进程信号收尸.投递信号(c, pid, 例["信号名"])
            r = 核心转储闸.标记致命退出(c, pid, 例["信号名"], 载荷名=f"core.{pid}")
            包 = 转储见证.再触发(c, pid)
            self.assertTrue(包["见证有无"], 例["册"])
            # 闸通过瞬间指纹快照写入成功夹具：库里指纹与落盘头八位对拍。
            行 = c.execute(
                "SELECT * FROM 转储见证表 WHERE 见证号=?", (包["见证号"],)
            ).fetchone()
            文件 = 转正根() / Path(行["正式区路径"]).name
            self.assertEqual(行["转储指纹"], 文件.read_bytes()[:8].hex())
            self.assertEqual(行["转储指纹"], 包["转储指纹"])
            self.assertEqual(行["闸号"], r["闸号"])
            self.assertEqual(行["落盘字节"], 文件.stat().st_size)
        self.assertTrue(转储见证.校核(c)["valid"])
        c.close()

    def test_走查同进程二次触发_无见证不得落盘(self):
        self._闸通过("911")
        c = 连接()
        # 再触发前转正根空：无见证无落盘。
        self.assertEqual([p for p in 转正根().iterdir() if p.is_file()], [])
        包 = 转储见证.再触发(c, "911")
        self.assertTrue(包["正式落盘"])
        见证文件 = sorted(p.name for p in 转正根().iterdir() if p.is_file())
        # 直接删见证行（模拟见证缺失）：核证立即灭徽、回空，不得追认残绿。
        c.execute("DELETE FROM 转储见证表 WHERE 进程号='911'")
        c.commit()
        拒 = 转储见证.核证(c, "911")
        self.assertFalse(拒["见证有无"])
        self.assertFalse(拒["转储徽"])
        self.assertEqual(拒["见证号"], "")
        self.assertFalse(拒["正式落盘"])
        # 闸仍在已闸水位：再触发重新同票焊新证（回闸刚通过水位），不借旧落盘冒充。
        重焊 = 转储见证.再触发(c, "911")
        self.assertTrue(重焊["见证有无"])
        self.assertTrue(重焊["转储徽"])
        self.assertTrue(重焊["正式落盘"])
        self.assertNotEqual(重焊["见证号"], 包["见证号"])
        新文件 = sorted(p.name for p in 转正根().iterdir() if p.is_file())
        self.assertEqual(len(新文件), len(见证文件) + 1)
        c.close()

    # —— 失败走查：揭见证后再触发 ——

    def test_失败走查_揭见证后再触发_只看转储徽与落盘有无(self):
        r = self._闸通过("920")
        c = 连接()
        包 = 转储见证.再触发(c, "920")
        self.assertTrue(包["转储徽"])
        见证号 = 包["见证号"]
        # 改闸（揭闸）入口：与再触发拆开，同票作废旧见证。
        改 = 转储见证.改闸揭闸(c, r["闸号"])
        self.assertTrue(改["转储见证空"])
        核 = 转储见证.核证(c, "920")
        self.assertFalse(核["转储徽"])
        self.assertFalse(核["见证有无"])
        self.assertEqual(核["见证号"], "")
        # 揭见证后再触发：闸已改，整票撤，不出假转储、不亮假绿。
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "920")
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "920", 见证号=见证号)
        再核 = 转储见证.核证(c, "920")
        self.assertFalse(再核["转储徽"])
        self.assertFalse(再核["正式落盘"])
        c.close()

    def test_失败夹具_鬼转_对照落盘有无与徽态(self):
        匣 = json.loads((预置目录 / "bf26_鬼转夹具.json").read_text(encoding="utf-8"))
        self.assertEqual(匣["后缀"], "鬼转")
        c = 连接()
        for 例 in 匣["例"]:
            pid = 例["进程号"]
            进程信号收尸.登记进程(c, pid, f"鬼工{pid}", "1")
            进程信号收尸.投递信号(c, pid, 例["信号名"])
            r = 核心转储闸.标记致命退出(c, pid, 例["信号名"], 载荷名=f"core.{pid}")
            转储见证.再触发(c, pid)
            # 按夹具破坏方式造失败态。
            if 例["破坏"] == "揭闸":
                转储见证.改闸揭闸(c, r["闸号"])
            elif 例["破坏"] == "手改指纹":
                w = c.execute(
                    "SELECT * FROM 转储见证表 WHERE 进程号=? AND 状态='生效'", (pid,)
                ).fetchone()
                c.execute(
                    "UPDATE 转储见证表 SET 转储指纹='0000000000000000' WHERE 见证号=?",
                    (w["见证号"],),
                )
                c.commit()
            elif 例["破坏"] == "腰斩":
                w = c.execute(
                    "SELECT * FROM 转储见证表 WHERE 进程号=? AND 状态='生效'", (pid,)
                ).fetchone()
                (转正根() / Path(w["正式区路径"]).name).unlink()
            核 = 转储见证.核证(c, pid)
            self.assertFalse(核["转储徽"], 例["册"])
            self.assertFalse(核["见证有无"], 例["册"])
            self.assertEqual(核["见证号"], "")
            with self.assertRaises(进程信号收尸.收尸异常):
                转储见证.再触发(c, pid)
        c.close()

    def test_手改转储指纹_整拒且徽灭(self):
        self._闸通过("930")
        c = 连接()
        包 = 转储见证.再触发(c, "930")
        c.execute(
            "UPDATE 转储见证表 SET 转储指纹='ffffffffffffffff' WHERE 见证号=?",
            (包["见证号"],),
        )
        c.commit()
        核 = 转储见证.核证(c, "930")
        self.assertFalse(核["转储徽"])
        self.assertFalse(核["见证有无"])
        with self.assertRaises(进程信号收尸.收尸异常) as cm:
            转储见证.再触发(c, "930")
        self.assertIn("转储指纹被手改", str(cm.exception))
        # 旧证作废，回闸刚通过水位：无生效见证。
        self.assertEqual(
            c.execute(
                "SELECT COUNT(*) n FROM 转储见证表 WHERE 闸号=? AND 状态='生效'",
                (包["闸号"],),
            ).fetchone()["n"],
            0,
        )
        c.close()

    def test_腰斩见证_拉起禁假转储绿回闸通过前(self):
        r = self._闸通过("931")
        c = 连接()
        包 = 转储见证.再触发(c, "931")
        (转正根() / Path(包["正式区路径摘要"]).name).unlink()
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "931")
        核 = 转储见证.核证(c, "931")
        self.assertFalse(核["转储徽"])
        self.assertFalse(核["正式落盘"])
        # 闸仍在「已闸」水位，只是见证空：可重新同票焊一张新证。
        g = c.execute("SELECT 态 FROM 转储闸 WHERE 闸号=?", (r["闸号"],)).fetchone()
        self.assertEqual(g["态"], "已闸")
        重焊 = 转储见证.再触发(c, "931")
        self.assertTrue(重焊["转储徽"])
        self.assertTrue(重焊["正式落盘"])
        c.close()

    def test_见证已写落盘未提交掐断_拉起徽回闸通过前(self):
        r = self._闸通过("932")
        c = 连接()
        g = c.execute("SELECT * FROM 转储闸 WHERE 闸号=?", (r["闸号"],)).fetchone()
        孤儿名 = f"{g['闸号']}-932-{转储见证.见证前缀}orphan.core"
        (转正根() / 孤儿名).write_bytes(b"ORPHAN-DUMP-BYTES")
        # 无见证票的正式区落盘：核证无徽，校核报无主落盘。
        核 = 转储见证.核证(c, "932")
        self.assertFalse(核["转储徽"])
        v = 转储见证.校核(c)
        self.assertFalse(v["valid"])
        self.assertIn("无主落盘", {d["类"] for d in v["差异"]})
        c.close()

    def test_邻进程见证贴甲_甲转储徽灭_串号停(self):
        ra = self._闸通过("940")
        rb = self._闸通过("941")
        c = 连接()
        包甲 = 转储见证.再触发(c, "940")
        # 乙的见证号/闸号拿去甲进程号上触发：禁映射邻进程，整拒。
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "941", 闸号=ra["闸号"])
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "941", 见证号=包甲["见证号"])
        乙核 = 转储见证.核证(c, "941")
        self.assertFalse(乙核["转储徽"])
        self.assertFalse(乙核["见证有无"])
        # 手工把甲的见证行贴到乙名下（互贴证）：指纹/文件名对不上，灭徽。
        c.execute(
            "UPDATE 转储见证表 SET 进程号='941' WHERE 见证号=?",
            (包甲["见证号"],),
        )
        c.commit()
        贴 = 转储见证.核证(c, "941")
        self.assertFalse(贴["转储徽"])
        v = 转储见证.校核(c)
        self.assertFalse(v["valid"])
        self.assertIn("邻程贴证", {d["类"] for d in v["差异"]})
        c.close()

    def test_临时区冒充正式区_跨根命中即假转储(self):
        self._闸通过("950")
        c = 连接()
        r = c.execute("SELECT 闸号 FROM 转储闸 WHERE 进程号='950'").fetchone()
        伪名 = f"{r['闸号']}-950-{转储见证.见证前缀}fake.core"
        (转临根() / 伪名).write_bytes(b"TEMP-ONLY-BYTES!")
        核 = 转储见证.核证(c, "950")
        self.assertFalse(核["转储徽"])
        self.assertFalse(核["正式落盘"])
        v = 转储见证.校核(c)
        self.assertIn("临时区假转储", {d["类"] for d in v["差异"]})
        # 走正式再触发：落转正根，临时残留被分色标记但不影响正式落盘成立。
        包 = 转储见证.再触发(c, "950")
        self.assertTrue(包["正式落盘"])
        self.assertTrue((转正根() / Path(包["正式区路径摘要"]).name).is_file())
        c.close()

    def test_改闸后旧见证号整包作废_复用回包锁死见证空(self):
        r = self._闸通过("960")
        c = 连接()
        包 = 转储见证.再触发(c, "960")
        旧号 = 包["见证号"]
        转储见证.改闸揭闸(c, r["闸号"])
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "960", 见证号=旧号)
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "960", 闸号=r["闸号"])
        核 = 转储见证.核证(c, "960")
        self.assertEqual(核["见证号"], "")
        self.assertFalse(核["转储徽"])
        c.close()

    def test_再触发对撞_双线程互斥整票撤(self):
        self._闸通过("970")
        果 = {}
        栏 = threading.Barrier(2)

        def 触(键):
            c = 连接()
            try:
                栏.wait()
                果[键] = ("ok", 转储见证.再触发(c, "970"))
            except Exception as e:
                果[键] = ("err", e)
            finally:
                c.close()

        t1, t2 = threading.Thread(target=触, args=("a",)), threading.Thread(target=触, args=("b",))
        t1.start(), t2.start()
        t1.join(), t2.join()
        self.assertEqual(len(果), 2)
        成 = [k for k, v in 果.items() if v[0] == "ok"]
        败 = [k for k, v in 果.items() if v[0] == "err"]
        self.assertEqual(len(成), 1, 果)
        self.assertEqual(len(败), 1, 果)
        self.assertIsInstance(果[败[0]][1], 进程信号收尸.收尸异常)
        c = 连接()
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 转储见证表 WHERE 状态='生效'").fetchone()["n"], 1
        )
        self.assertEqual(len([p for p in 转正根().iterdir() if p.is_file()]), 1)
        self.assertTrue(转储见证.校核(c)["valid"])
        c.close()

    def test_错码与非致命_转储见证空同屏(self):
        c = 连接()
        进程信号收尸.登记进程(c, "980", "错码工", "1")
        进程信号收尸.标记退出(c, "980", 3)
        with self.assertRaises(进程信号收尸.收尸异常):
            转储见证.再触发(c, "980")
        核 = 转储见证.核证(c, "980")
        self.assertFalse(核["见证有无"])
        self.assertFalse(核["转储徽"])
        self.assertEqual(核["见证号"], "")
        self.assertEqual(核["核对号"], "")
        self.assertEqual(核["转储态"], "无闸")
        c.close()

    def test_断言脚本只认转正根_文件头八位(self):
        """断言脚本只认转正根文件头：临时区同名字节不参与指纹。"""
        self._闸通过("990")
        c = 连接()
        包 = 转储见证.再触发(c, "990")
        名 = Path(包["正式区路径摘要"]).name
        # 临时区放同名干扰字节。
        (转临根() / 名).write_bytes(b"X" * 32)
        正头 = (转正根() / 名).read_bytes()[:8].hex()
        临头 = (转临根() / 名).read_bytes()[:8].hex()
        self.assertNotEqual(正头, 临头)
        self.assertEqual(包["转储指纹"], 正头)
        self.assertNotEqual(包["转储指纹"], 临头)
        c.close()

    def test_转储页指纹列与核证字段对齐_分色字段齐(self):
        self._闸通过("991")
        c = 连接()
        转储见证.再触发(c, "991")
        页 = 转储见证.转储页增项(
            c, dict(c.execute("SELECT * FROM 转储闸 WHERE 进程号='991'").fetchone())
        )
        核 = 转储见证.核证(c, "991")
        for 列 in ("转储指纹", "见证号", "核对号", "正式区路径摘要", "落盘字节", "转储徽", "见证有无"):
            self.assertEqual(页[列], 核[列], 列)
        self.assertIn("正式落盘", 页)
        self.assertIn("临时区命中", 页)
        c.close()

    def test_bf26并发夹具_对撞截断失败闭不留半票(self):
        夹 = json.loads((预置目录 / "bf26_并发夹具.json").read_text(encoding="utf-8"))
        self.assertEqual(夹["expect"], "fail_closed_no_half")
        self.assertEqual(夹["lanes"], ["proof_register", "write_path"])
        self._闸通过("971")
        果 = {}
        栏 = threading.Barrier(2)

        def 触(k):
            c = 连接()
            try:
                栏.wait()
                转储见证.再触发(c, "971")
                果[k] = "ok"
            except Exception:
                果[k] = "err"
            finally:
                c.close()

        ts = [threading.Thread(target=触, args=(k,)) for k in ("proof_register", "write_path")]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(果.values()), ["err", "ok"])
        c = 连接()
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 转储见证表 WHERE 状态='生效'").fetchone()["n"], 1
        )
        self.assertEqual(len([p for p in 转正根().iterdir() if p.is_file()]), 1)
        self.assertEqual(list(转临根().iterdir()), [])  # 无临时区半截残留
        c.close()

    def test_bf26删证明夹具_删证后再写可观察分裂(self):
        夹 = json.loads((预置目录 / "bf26_删证明夹具.json").read_text(encoding="utf-8"))
        self.assertEqual(夹["steps"], [
            "seed_base_success", "delete_proof_row", "retry_write_path", "assert_observable_split"
        ])
        self._闸通过("972")
        c = 连接()
        转储见证.再触发(c, "972")  # seed_base_success
        c.execute("DELETE FROM 转储见证表 WHERE 进程号='972'")  # delete_proof_row
        c.commit()
        分裂 = 转储见证.核证(c, "972")
        # assert_observable_split：无见证时旧落盘不追认，徽灭、指纹回空，与闸派生灯分裂。
        self.assertFalse(分裂["转储徽"])
        self.assertEqual(分裂["转储指纹"], "")
        self.assertEqual(分裂["见证号"], "")
        self.assertTrue(核心转储闸.读口(c, "972")["已转储灯"])
        重 = 转储见证.再触发(c, "972")  # retry_write_path：重新同票焊证
        self.assertTrue(重["转储徽"])
        self.assertTrue(重["正式落盘"])
        c.close()


if __name__ == "__main__":
    unittest.main()
