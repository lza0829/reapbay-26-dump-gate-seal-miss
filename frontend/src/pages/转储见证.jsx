import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 页转储见证() {
  const [rows, setRows] = useState(null);
  const [pid, setPid] = useState("10");
  const [单, set单] = useState(null);
  const [err, setErr] = useState("");
  const reload = () =>
    取("/核证/转储见证")
      .then(setRows)
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 核 = () =>
    取(`/转储见证/核证?进程号=${encodeURIComponent(pid)}`)
      .then(set单)
      .catch((e) => setErr(String(e.message || e)));
  const 再触发 = () =>
    递("/转储见证/再触发", { 进程号: pid })
      .then((r) => {
        set单(r);
        reload();
      })
      .catch((e) => {
        setErr(String(e.message || e));
        核();
      });
  return (
    <div>
      <h1 className="题">转储见证核证</h1>
      <p className="述">
        同票转储见证臂（唯一臂）：闸通过后再触发必须核见见证——同票交进程号、转储指纹、见证时；无见证不得假转储、转储徽不维持绿。见证号前缀「转证-」，正式根「转正根」与临时根「转临根」分根，跨根命中即假转储；错码回包转储见证空。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="主钮" onClick={再触发}>
          闸通过后再触发
        </button>
        <button className="次" onClick={核}>
          核证
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>

      {单 && (
        <>
          <h2 className="节题">核证交回 · {单.进程号}（进程号/转储指纹/见证有无/转储徽/核对号同屏）</h2>
          <Table
            columns={[
              { key: "见证有无", title: "见证有无", render: (r) => (r.见证有无 ? "有" : "无（转储见证空）"), className: (r) => (r.见证有无 ? "通" : "拒") },
              { key: "转储徽", title: "转储徽", render: (r) => (r.转储徽 ? "● 绿" : "○ 灭"), className: (r) => (r.转储徽 ? "通" : "拒") },
              { key: "转储指纹", title: "转储指纹（转正根头八位）", render: (r) => r.转储指纹 || "—" },
              { key: "见证号", title: "见证号", render: (r) => r.见证号 || "—" },
              { key: "闸号", title: "闸号", render: (r) => r.闸号 || "—" },
              { key: "核对号", title: "核对号", render: (r) => r.核对号 || "—" },
              { key: "落盘字节", title: "落盘字节" },
              { key: "正式落盘", title: "正式落盘", render: (r) => (r.正式落盘 ? "转正根" : "无"), className: (r) => (r.正式落盘 ? "通" : "拒") },
              { key: "临时区命中", title: "临时区命中", render: (r) => (r.临时区命中 ? "转临根·假转储" : "无"), className: (r) => (r.临时区命中 ? "拒" : "") },
              { key: "见证时", title: "见证时", render: (r) => r.见证时 || "—" },
              { key: "转储态", title: "转储态" },
            ]}
            rows={[单]}
          />
        </>
      )}

      <h2 className="节题">见证落库（转储见证夹，与缺口假转储夹分家；一票一证，两侧都留即破）</h2>
      <Table
        columns={[
          { key: "见证号", title: "见证号", render: (r) => r.见证号 || "—" },
          { key: "闸号", title: "闸号" },
          { key: "进程号", title: "进程号" },
          { key: "信号名", title: "信号名" },
          { key: "状态", title: "状态", className: (r) => (r.状态 === "生效" ? "通" : "拒") },
          { key: "转储指纹", title: "转储指纹（头八位）", render: (r) => r.转储指纹 || "—" },
          { key: "落盘字节", title: "落盘字节" },
          {
            key: "正式区路径",
            title: "正式区路径摘要",
            render: (r) => (r.正式区路径 ? <span className="通">{r.正式区路径}</span> : <span className="拒">转储见证空</span>),
          },
          { key: "核对号", title: "核对号", render: (r) => r.核对号 || "—" },
          { key: "见证时", title: "见证时", render: (r) => r.见证时 || "—" },
        ]}
        rows={rows?.证明 || []}
        empty="暂无见证"
      />

      <h2 className="节题">逐进程核证（页角转储见证空与见证有无同向）</h2>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "见证有无", title: "见证有无", render: (r) => (r.见证有无 ? "有" : "无"), className: (r) => (r.见证有无 ? "通" : "拒") },
          { key: "转储徽", title: "转储徽", render: (r) => (r.转储徽 ? "● 绿" : "○ 灭"), className: (r) => (r.转储徽 ? "通" : "拒") },
          { key: "转储指纹", title: "转储指纹", render: (r) => r.转储指纹 || "—" },
          { key: "见证号", title: "见证号", render: (r) => r.见证号 || "—" },
          { key: "核对号", title: "核对号", render: (r) => r.核对号 || "—" },
          { key: "转储态", title: "转储态" },
        ]}
        rows={rows?.核证 || []}
        empty="暂无"
      />
    </div>
  );
}
