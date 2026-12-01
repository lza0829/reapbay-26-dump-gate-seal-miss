import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [err, setErr] = useState("");
  const reload = () => 取("/收尸验").then(setV).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "僵尸数", 值: v.僵尸数 },
        { 项: "待收数", 值: v.待收数 },
      ]
    : [];
  const 幽灵 = (v?.幽灵僵尸无队 || []).map((x) => ({ 进程号: x }));
  const 多队 = (v?.队列无对应僵尸 || []).map((x) => ({ 进程号: x }));
  const 闸 = v?.转储闸;
  const 指纹 = 闸 ? Object.entries(闸.指纹).map(([k, val]) => ({ 项: k, 值: String(val) })) : [];
  const 差异 = 闸?.差异 || [];
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">核对僵尸态与收割队列同票：幽灵僵尸无队 / 队列无对应僵尸 → valid=false。联动核心转储闸：回溯闸号与退出账同向，差异区写转储无闸标。</p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">幽灵僵尸无队</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={幽灵} empty="无" />
      <h2 className="节题">队列无对应僵尸</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={多队} empty="无" />
      {闸 && (
        <>
          <h2 className="节题">核心转储闸 · 转储湾指纹（{闸.口径}）</h2>
          <Table
            columns={[
              { key: "项", title: "项" },
              { key: "值", title: "值", className: (r) => (r.值 === "true" ? "通" : "拒") },
            ]}
            rows={[
              { 项: "valid", 值: String(闸.valid) },
              ...指纹,
              { 项: "闸数", 值: String(闸.闸数) },
              { 项: "已闸", 值: String(闸.已闸) },
              { 项: "已揭", 值: String(闸.已揭) },
            ]}
          />
          <h2 className="节题">差异区（转储无闸标 / 非致命误标 / 邻程塞证 / 闸账分叉 / 核对位错）</h2>
          <Table
            columns={[
              { key: "类", title: "类", className: () => "拒" },
              { key: "进程号", title: "进程号" },
              { key: "账号", title: "退出账号" },
              { key: "闸号", title: "闸号", render: (r) => r.闸号 || "—" },
              { key: "说明", title: "说明" },
            ]}
            rows={差异}
            empty="无差异"
          />
        </>
      )}
      {v?.转储见证 && (
        <>
          <h2 className="节题">转储见证校核（{v.转储见证.口径}）</h2>
          <Table
            columns={[
              { key: "项", title: "项" },
              { key: "值", title: "值", className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : "") },
            ]}
            rows={[
              { 项: "valid", 值: String(v.转储见证.valid) },
              { 项: "见证总数", 值: String(v.转储见证.见证总数) },
              { 项: "生效见证", 值: String(v.转储见证.生效见证) },
              { 项: "作废见证", 值: String(v.转储见证.作废见证) },
            ]}
          />
          <h2 className="节题">见证差异区（见证失效 / 邻程贴证 / 临时区冒充 / 临时区假转储 / 无主落盘）</h2>
          <Table
            columns={[
              { key: "类", title: "类", className: () => "拒" },
              { key: "进程号", title: "进程号", render: (r) => r.进程号 || "—" },
              { key: "闸号", title: "闸号", render: (r) => r.闸号 || "—" },
              { key: "见证号", title: "见证号", render: (r) => r.见证号 || "—" },
              { key: "说明", title: "说明" },
            ]}
            rows={v.转储见证.差异}
            empty="无差异"
          />
        </>
      )}
    </div>
  );
}
