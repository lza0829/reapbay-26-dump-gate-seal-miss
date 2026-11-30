import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 退出账() {
  const [rows, setRows] = useState([]);
  const [pid, setPid] = useState("10");
  const [sig, setSig] = useState("SIGSEGV");
  const [err, setErr] = useState("");
  const reload = () => 取("/退出账").then(setRows).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 跑 = (p) => p.then(reload).catch((e) => setErr(String(e.message || e)));
  return (
    <div>
      <h1 className="题">退出账</h1>
      <p className="述">
        标记退出同票写入退出账，进程态切僵尸并入收割队列；致命信号退出经核心转储闸同票落闸证，转储宣称由闸证派生（无闸证不宣称完成）。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="主钮" onClick={() => 跑(递("/退出账/标记", { 进程号: pid, 退出码: 0 }))}>
          标记退出
        </button>
        <select value={sig} onChange={(e) => setSig(e.target.value)}>
          <option value="SIGABRT">SIGABRT（中止）</option>
          <option value="SIGSEGV">SIGSEGV（异常终止）</option>
        </select>
        <button className="主钮" onClick={() => 跑(递("/转储闸/致命退出", { 进程号: pid, 信号名: sig }))}>
          致命退出落闸
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <Table
        columns={[
          { key: "账号", title: "账号" },
          { key: "进程号", title: "进程号" },
          { key: "退出码", title: "退出码" },
          { key: "信号名", title: "信号名", render: (r) => r.信号名 || "—" },
          {
            key: "闸号",
            title: "闸号",
            render: (r) => (r.闸号 ? <Link to="/转储湾">{r.闸号}</Link> : "—"),
          },
          {
            key: "转储宣称",
            title: "转储宣称",
            className: (r) => (r.转储宣称 === "完成" ? "通" : r.转储宣称 === "整拒" ? "拒" : ""),
          },
          { key: "退出时", title: "退出时" },
          { key: "说明", title: "说明", render: (r) => r.说明 || "—" },
        ]}
        rows={rows}
      />
    </div>
  );
}
