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
  const 再触发 = (进程号) =>
    递("/转储见证/再触发", { 进程号 }).then(reload).catch((e) => setErr(String(e.message || e)));
  return (
    <div>
      <h1 className="题">转储湾</h1>
      <p className="述">
        同票闸证臂：致命退出与闸证同票落库，转储闸表为唯一真相。闸通过后再触发另走同票转储见证臂——无见证不得假转储、不维持转储绿；转储指纹取转正根文件头八位，徽色禁止代指纹。转正根/转临根分根，跨根命中即假转储。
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
        <button className="主钮" onClick={() => 跑(再触发(pid))}>
          闸通过后再触发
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
          <h2 className="节题">只读口 · {读.进程号}（闸基座灯与见证转储徽分两列，皆派生）</h2>
          <Table
            columns={[
              { key: "闸证有无", title: "闸证有无", render: (r) => (r.闸证有无 ? "有" : "无"), className: (r) => (r.闸证有无 ? "通" : "拒") },
              { key: "转储态", title: "闸侧转储态" },
              { key: "已转储灯", title: "闸派生灯", render: (r) => (r.已转储灯 ? "● 亮" : "○ 灭"), className: (r) => (r.已转储灯 ? "通" : "拒") },
              { key: "退出宣称", title: "退出宣称", className: (r) => (r.退出宣称 === "完成" ? "通" : r.退出宣称 === "整拒" ? "拒" : "") },
              { key: "闸号", title: "闸号" },
              { key: "核对位", title: "闸核对位" },
              { key: "载荷摘要", title: "载荷摘要" },
            ]}
            rows={[读]}
          />
          {读.转储见证 && (
            <Table
              columns={[
                { key: "见证有无", title: "见证有无", render: (r) => (r.见证有无 ? "有" : "无（转储见证空）"), className: (r) => (r.见证有无 ? "通" : "拒") },
                { key: "转储徽", title: "转储徽", render: (r) => (r.转储徽 ? "● 绿（只跟见证）" : "○ 灭（禁假绿）"), className: (r) => (r.转储徽 ? "通" : "拒") },
                { key: "转储指纹", title: "转储指纹（文件头八位）", render: (r) => r.转储指纹 || "—" },
                { key: "见证号", title: "见证号（转证-）", render: (r) => r.见证号 || "—" },
                { key: "核对号", title: "核对号", render: (r) => r.核对号 || "—" },
                { key: "落盘字节", title: "落盘字节" },
                { key: "正式落盘", title: "正式落盘", render: (r) => (r.正式落盘 ? "转正根" : "无"), className: (r) => (r.正式落盘 ? "通" : "拒") },
                { key: "临时区命中", title: "临时区命中", render: (r) => (r.临时区命中 ? "转临根·假转储" : "无"), className: (r) => (r.临时区命中 ? "拒" : "") },
                { key: "转储态", title: "见证侧转储态" },
              ]}
              rows={[读.转储见证]}
            />
          )}
        </>
      )}
      <h2 className="节题">转储闸 × 转储见证（闸票与见证分格，指纹列与核证字段对齐）</h2>
      <Table
        columns={[
          { key: "闸号", title: "闸号", render: (r) => <Link to="/退出账">{r.闸号}</Link> },
          { key: "进程号", title: "进程号" },
          { key: "信号名", title: "信号名" },
          { key: "态", title: "闸态", className: (r) => (r.态 === "已闸" ? "通" : "拒") },
          { key: "载荷名", title: "载荷名（相对名）" },
          { key: "载荷摘要", title: "载荷摘要" },
          { key: "见证有无", title: "见证有无", render: (r) => (r.见证有无 ? "有" : "无"), className: (r) => (r.见证有无 ? "通" : "拒") },
          { key: "转储徽", title: "转储徽", render: (r) => (r.转储徽 ? "● 绿" : "○ 灭"), className: (r) => (r.转储徽 ? "通" : "拒") },
          { key: "转储指纹", title: "转储指纹（头八位）", render: (r) => r.转储指纹 || "—" },
          { key: "落盘字节", title: "落盘字节", render: (r) => (r.落盘字节 ? String(r.落盘字节) : "—") },
          {
            key: "正式区路径摘要",
            title: "正式区路径摘要",
            render: (r) =>
              r.正式区路径摘要 ? (
                <span className="通">{r.正式区路径摘要}</span>
              ) : (
                <span className="拒">转储见证空</span>
              ),
          },
          {
            key: "临时区命中",
            title: "临时区命中",
            render: (r) => (r.临时区命中 ? <span className="拒">转临根命中·假转储</span> : "—"),
          },
          { key: "核对号", title: "核对号", render: (r) => r.核对号 || "—" },
          { key: "见证时", title: "见证时", render: (r) => r.见证时 || "—" },
          {
            key: "操作",
            title: "操作",
            render: (r) => (
              <span className="行">
                <button className="主钮" onClick={() => 跑(再触发(r.进程号))}>
                  再触发
                </button>
                {r.态 === "已闸" ? (
                  <button className="次" onClick={() => 跑(递("/转储闸/揭闸", { 闸号: r.闸号 }))}>
                    改闸揭闸
                  </button>
                ) : (
                  "—"
                )}
              </span>
            ),
          },
        ]}
        rows={rows}
        empty="暂无闸证"
      />
    </div>
  );
}
