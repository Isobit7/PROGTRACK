import { useState } from "react";
import type { ManagerTenureBand, RetentionDriverItem, TeamSummaryItem } from "../types";

export interface HorizontalBarDatum {
  id: string;
  label: string;
  value: number;
  displayValue: string;
  sublabel?: string;
  tone?: "stone" | "accent" | "alert";
}

export function HorizontalBarViz({
  title,
  subtitle,
  items,
  maxValue,
  cutoffValue,
  cutoffLabel,
  selectedId,
  onSelect,
  takeaway,
}: {
  title: string;
  subtitle?: string;
  items: HorizontalBarDatum[];
  maxValue?: number;
  cutoffValue?: number;
  cutoffLabel?: string;
  selectedId?: string | null;
  onSelect?: (id: string) => void;
  takeaway?: string;
}) {
  const computedMax = maxValue ?? Math.max(10, ...items.map((i) => i.value)) * 1.15;

  return (
    <div className="ledger-card flex h-full flex-col justify-between p-5">
      <div>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h3 className="text-[15px] font-medium text-[#1F1B16]">{title}</h3>
            {subtitle ? <p className="mt-0.5 text-[12px] text-[#7B7266]">{subtitle}</p> : null}
          </div>
          {cutoffValue !== undefined ? (
            <span className="font-mono-tabular text-[11px] text-[#0B5550]">
              {cutoffLabel || `Threshold: ${cutoffValue}`}
            </span>
          ) : null}
        </div>

        <div className="relative mt-5 space-y-3">
          {cutoffValue !== undefined ? (
            <div
              aria-hidden="true"
              className="pointer-events-none absolute top-0 bottom-0 z-10 border-l border-dashed border-[#0F766E]/65"
              style={{ left: `${Math.min(96, Math.max(4, (cutoffValue / computedMax) * 100))}%` }}
            />
          ) : null}

          {items.map((item) => {
            const pct = Math.min(100, Math.max(1.5, (item.value / computedMax) * 100));
            const isSelected = selectedId && selectedId === item.id;
            const barColor =
              item.tone === "alert"
                ? "#C2410C"
                : item.tone === "accent"
                  ? "#0F766E"
                  : "#CFC7BA";

            return (
              <div
                key={item.id}
                onClick={onSelect ? () => onSelect(item.id) : undefined}
                className={`ui-transition rounded-[8px] px-2 py-1.5 ${
                  onSelect ? "cursor-pointer hover:bg-[#EFE9DF]/60" : ""
                } ${isSelected ? "bg-[#EFE9DF]" : ""}`}
              >
                <div className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
                  <span className="truncate font-medium text-[#1F1B16]">
                    {item.label}
                    {item.sublabel ? (
                      <span className="ml-2 text-[12px] font-normal text-[#7B7266]">{item.sublabel}</span>
                    ) : null}
                  </span>
                  <span className="font-mono-tabular shrink-0 text-[12px] font-medium text-[#5E554A]">
                    {item.displayValue}
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-[4px] bg-[#F7F4EE]">
                  <div
                    className="h-full rounded-[4px] transition-all duration-300"
                    style={{ width: `${pct}%`, backgroundColor: barColor }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {takeaway ? (
        <div className="mt-4 border-t pt-3 text-[13px] text-[#5E554A] ledger-hairline">{takeaway}</div>
      ) : null}
    </div>
  );
}

export function DivergingDriverViz({
  title,
  drivers,
  takeaway,
}: {
  title: string;
  drivers: RetentionDriverItem[];
  takeaway?: string;
}) {
  const maxAbs = Math.max(0.6, ...drivers.map((d) => Math.abs(d.impact))) * 1.08;

  return (
    <div className="ledger-card flex h-full flex-col justify-between p-5">
      <div>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-[15px] font-medium text-[#1F1B16]">{title}</h3>
          <span className="font-mono-tabular text-[11px] text-[#7B7266]">
            Teal supports retention · Rust raises risk
          </span>
        </div>

        <div className="mt-5 space-y-2.5">
          {drivers.map((drv) => {
            const widthPct = Math.min(48, (Math.abs(drv.impact) / maxAbs) * 48);
            const isRisk = drv.direction === "increases_risk";
            return (
              <div key={drv.label} className="grid grid-cols-12 items-center gap-2 text-[13px]">
                <div className="col-span-5 truncate text-[#1F1B16]">{drv.label}</div>
                <div className="col-span-6 relative flex h-5 items-center">
                  <div className="absolute left-1/2 top-0 bottom-0 w-px bg-[rgba(31,27,22,0.16)]" />
                  <div
                    className="absolute h-2.5 rounded-[3px]"
                    style={{
                      width: `${widthPct}%`,
                      left: isRisk ? "50%" : `${50 - widthPct}%`,
                      backgroundColor: isRisk ? "#C2410C" : "#0F766E",
                    }}
                  />
                </div>
                <div
                  className={`font-mono-tabular col-span-1 text-right text-[12px] font-medium ${
                    isRisk ? "text-[#C2410C]" : "text-[#0F766E]"
                  }`}
                >
                  {drv.impact > 0 ? `+${drv.impact.toFixed(2)}` : drv.impact.toFixed(2)}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {takeaway ? (
        <div className="mt-4 border-t pt-3 text-[13px] text-[#5E554A] ledger-hairline">{takeaway}</div>
      ) : null}
    </div>
  );
}

export function TenureComparisonChart({
  bands,
  takeaway,
}: {
  bands: ManagerTenureBand[];
  takeaway?: string;
}) {
  const maxPct = Math.max(30, ...bands.flatMap((b) => [b.turnoverRatePct, b.avgPromotionWaitPct])) * 1.15;

  return (
    <div className="ledger-card flex h-full flex-col justify-between p-5">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-[15px] font-medium text-[#1F1B16]">
              Manager tenure vs turnover and promotion wait
            </h3>
            <p className="mt-0.5 text-[12px] text-[#7B7266]">
              Grouped percentage view across years with current manager
            </p>
          </div>
          <div className="flex items-center gap-4 text-[12px] text-[#5E554A]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-[2px] bg-[#C2410C]" />
              Turnover %
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-[2px] bg-[#0F766E]" />
              Promotion wait %
            </span>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-4 items-end gap-4 border-b pb-3 ledger-hairline" style={{ height: 220 }}>
          {bands.map((b) => {
            const turnH = Math.max(6, (b.turnoverRatePct / maxPct) * 165);
            const waitH = Math.max(6, (b.avgPromotionWaitPct / maxPct) * 165);
            return (
              <div key={b.band} className="flex flex-col items-center">
                <div className="flex items-end gap-2">
                  <div className="flex flex-col items-center">
                    <span className="font-mono-tabular mb-1 text-[11px] text-[#C2410C]">
                      {b.turnoverRatePct.toFixed(1)}%
                    </span>
                    <div
                      className="w-7 rounded-t-[4px] bg-[#C2410C]"
                      style={{ height: `${turnH}px` }}
                    />
                  </div>
                  <div className="flex flex-col items-center">
                    <span className="font-mono-tabular mb-1 text-[11px] text-[#0B5550]">
                      {b.avgPromotionWaitPct.toFixed(1)}%
                    </span>
                    <div
                      className="w-7 rounded-t-[4px] bg-[#0F766E]"
                      style={{ height: `${waitH}px` }}
                    />
                  </div>
                </div>
                <div className="font-mono-tabular mt-2.5 text-[12px] font-medium text-[#1F1B16]">{b.band}</div>
                <div className="font-mono-tabular text-[11px] text-[#7B7266]">{b.employees} staff</div>
              </div>
            );
          })}
        </div>
      </div>

      {takeaway ? <div className="mt-3 text-[13px] text-[#5E554A]">{takeaway}</div> : null}
    </div>
  );
}

export function TeamScatterViz({
  teams,
  selectedTeam,
  onSelectTeam,
}: {
  teams: TeamSummaryItem[];
  selectedTeam: string;
  onSelectTeam: (team: string) => void;
}) {
  const [hovered, setHovered] = useState<TeamSummaryItem | null>(null);
  if (teams.length === 0) return null;

  const width = 760;
  const height = 270;
  const padL = 48;
  const padR = 24;
  const padT = 20;
  const padB = 36;

  const xMax = Math.max(75, ...teams.map((t) => t.managerContinuityPct)) + 5;
  const yMax = Math.max(45, ...teams.map((t) => t.promotionWaitPct)) + 6;
  const avgX = teams.reduce((a, t) => a + t.managerContinuityPct, 0) / teams.length;
  const avgY = teams.reduce((a, t) => a + t.promotionWaitPct, 0) / teams.length;
  const maxHead = Math.max(10, ...teams.map((t) => t.headcount));

  const mapX = (x: number) => padL + (x / xMax) * (width - padL - padR);
  const mapY = (y: number) => height - padB - (y / yMax) * (height - padT - padB);

  return (
    <div className="ledger-card p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 className="text-[15px] font-medium text-[#1F1B16]">
            Team continuity vs promotion wait ({teams.length} teams)
          </h3>
          <p className="mt-0.5 text-[12px] text-[#7B7266]">
            Click any bubble to filter employees by team · dotted crosshairs show averages
          </p>
        </div>
        {hovered ? (
          <div className="font-mono-tabular text-[12px] text-[#1F1B16]">
            {hovered.team}: {hovered.headcount} staff · {hovered.turnoverRatePct}% turnover · {hovered.promotionWaitPct}% wait
          </div>
        ) : (
          <div className="font-mono-tabular text-[11px] text-[#7B7266]">Bubble size = headcount</div>
        )}
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="mt-3 w-full overflow-visible">
        {[0, 25, 50, 75].map((tick) => {
          if (tick > yMax) return null;
          const yy = mapY(tick);
          return (
            <g key={tick}>
              <line x1={padL} y1={yy} x2={width - padR} y2={yy} stroke="rgba(31,27,22,0.06)" />
              <text
                x={padL - 8}
                y={yy + 4}
                textAnchor="end"
                className="font-mono-tabular fill-[#7B7266] text-[10px]"
              >
                {tick}%
              </text>
            </g>
          );
        })}

        <line
          x1={mapX(avgX)}
          y1={padT}
          x2={mapX(avgX)}
          y2={height - padB}
          stroke="rgba(31,27,22,0.18)"
          strokeDasharray="4 4"
        />
        <line
          x1={padL}
          y1={mapY(avgY)}
          x2={width - padR}
          y2={mapY(avgY)}
          stroke="rgba(31,27,22,0.18)"
          strokeDasharray="4 4"
        />

        <text
          x={(padL + width - padR) / 2}
          y={height - 6}
          textAnchor="middle"
          className="fill-[#5E554A] text-[11px]"
        >
          Average manager continuity (%)
        </text>

        {teams.map((t) => {
          const cx = mapX(t.managerContinuityPct);
          const cy = mapY(t.promotionWaitPct);
          const r = 6 + Math.sqrt(t.headcount / maxHead) * 16;
          const isSel = selectedTeam === t.team;
          const fill =
            t.turnoverRatePct >= 20 ? "#C2410C" : t.promotionWaitPct >= avgY ? "#0F766E" : "#A59B8C";
          return (
            <g
              key={t.team}
              className="cursor-pointer"
              onMouseEnter={() => setHovered(t)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => onSelectTeam(selectedTeam === t.team ? "All" : t.team)}
            >
              <circle
                cx={cx}
                cy={cy}
                r={r}
                fill={fill}
                fillOpacity={isSel ? 0.92 : 0.65}
                stroke={isSel ? "#1F1B16" : "#FDFBF7"}
                strokeWidth={isSel ? 2.2 : 1.5}
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function PcaClusterScatter({
  points,
}: {
  points: Array<{
    EmployeeID: number | string;
    PC1: number;
    PC2: number;
    ClusterName: string;
  }>;
}) {
  if (points.length === 0) return null;
  const width = 560;
  const height = 260;
  const pad = 28;
  const xs = points.map((p) => p.PC1);
  const ys = points.map((p) => p.PC2);
  const xMin = Math.min(...xs);
  const xMax = Math.max(...xs);
  const yMin = Math.min(...ys);
  const yMax = Math.max(...ys);

  const sx = (x: number) => pad + ((x - xMin) / Math.max(0.1, xMax - xMin)) * (width - pad * 2);
  const sy = (y: number) => height - pad - ((y - yMin) / Math.max(0.1, yMax - yMin)) * (height - pad * 2);

  const colorMap: Record<string, string> = {
    "Early-Tenure Explorers": "#C2410C",
    "Promotion-Stalled Stagnation": "#0F766E",
    "Steady Contributors": "#A59B8C",
    "Long-Tenure Senior Veterans": "#5E554A",
  };

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full rounded-[8px] border border-[rgba(31,27,22,0.08)] bg-[#F7F4EE]/50">
      {points.map((pt, idx) => (
        <circle
          key={`${pt.EmployeeID}-${idx}`}
          cx={sx(pt.PC1)}
          cy={sy(pt.PC2)}
          r={2.8}
          fill={colorMap[pt.ClusterName] || "#7B7266"}
          fillOpacity={0.62}
        />
      ))}
    </svg>
  );
}
