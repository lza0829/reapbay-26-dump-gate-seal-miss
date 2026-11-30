import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 转储湾() {
  const [rows, setRows] = useState([]);
  const [pid, setPid] = useState("10");
  const [sig, setSig] = useState("SIGSEGV");
  const [读, set读] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => 取("/转储湾").then(setRows).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 跑 = (p) => p.then(reload).catch((e) => setErr(String(e.message || e)));
  const 读口 = () =>
    取(`/转储闸/读口?进程号=${encodeURIComponent(pid)}`)
      .then(set读)
      .catch((e) => setErr(String(e.message || e)));
  return (
    <div>
      <h1 className="题">转储湾</h1>
      <p className="述">
        同票闸证臂：致命退出与闸证同票落库，转储闸表为唯一真相；界面转储灯只是派生显示，单独点亮不算闸证。载荷只留相对名与摘要（哈希前八位），禁止绝对路径。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <select value={sig} onChange={(e) => setSig(e.target.value)}>
          <option value="SIGABRT">SIGABRT（中止）</option>
          <option value="SIGSEGV">SIGSEGV（异常终止）</option>
        </select>
        <button className="主钮" onClick={() => 跑(递("/转储闸/致命退出", { 进程号: pid, 信号名: sig }))}>
          致命退出落闸
        </button>
        <button className="次" onClick={读口}>
          读口核对
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      {读 && (
        <>
          <h2 className="节题">只读口 · {读.进程号}（灯与宣称分两列，皆派生）</h2>
          <Table
            columns={[
              { key: "闸证有无", title: "闸证有无", render: (r) => (r.闸证有无 ? "有" : "无"), className: (r) => (r.闸证有无 ? "通" : "拒") },
              { key: "转储态", title: "转储态" },
              { key: "已转储灯", title: "已转储灯", render: (r) => (r.已转储灯 ? "● 亮" : "○ 灭"), className: (r) => (r.已转储灯 ? "通" : "拒") },
              { key: "退出宣称", title: "退出宣称", className: (r) => (r.退出宣称 === "完成" ? "通" : r.退出宣称 === "整拒" ? "拒" : "") },
              { key: "闸号", title: "闸号" },
              { key: "账号", title: "退出账号" },
              { key: "核对位", title: "核对位" },
              { key: "载荷摘要", title: "载荷摘要" },
              { key: "信号摘要", title: "信号摘要", render: (r) => (r.信号摘要 ? `${r.信号摘要.令号}·${r.信号摘要.信号名}` : "—") },
            ]}
            rows={[读]}
          />
        </>
      )}
      <h2 className="节题">转储闸（闸号与退出账号分列，可回跳）</h2>
      <Table
        columns={[
          { key: "闸号", title: "闸号", render: (r) => <Link to="/退出账">{r.闸号}</Link> },
          { key: "账号", title: "退出账号" },
          { key: "进程号", title: "进程号" },
          { key: "信号名", title: "信号名" },
          { key: "信号类", title: "信号类" },
          { key: "态", title: "态", className: (r) => (r.态 === "已闸" ? "通" : "拒") },
          { key: "载荷名", title: "载荷名（相对名）" },
          { key: "载荷摘要", title: "载荷摘要" },
          { key: "核对位", title: "核对位" },
          { key: "落闸时", title: "落闸时" },
          {
            key: "操作",
            title: "操作",
            render: (r) =>
              r.态 === "已闸" ? (
                <button className="次" onClick={() => 跑(递("/转储闸/揭闸", { 闸号: r.闸号 }))}>
                  揭闸
                </button>
              ) : (
                "—"
              ),
          },
        ]}
        rows={rows}
        empty="暂无闸证"
      />
    </div>
  );
}
