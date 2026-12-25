import React from "react";
import { RotateCcw, ChevronRight } from "lucide-react";
import type { EmployeeItem, FilterState, WorkflowStatus } from "../types";

export interface StatCardItem {
  label: string;
  value: string;
  note: string;
  tone?: "default" | "accent" | "alert";
}

export function StatCardGrid({ cards }: { cards: StatCardItem[] }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((card) => {
        const valueColor =
          card.tone === "alert"
            ? "text-[#C2410C]"
            : card.tone === "accent"
              ? "text-[#0F766E]"
              : "text-[#1F1B16]";
        return (
          <div key={card.label} className="ledger-card px-5 py-4">
            <div className="text-[13px] text-[#5E554A]">{card.label}</div>
            <div className={`font-mono-tabular mt-2 text-[28px] font-medium leading-none ${valueColor}`}>
              {card.value}
            </div>
            <div className="mt-2 text-[12px] leading-snug text-[#7B7266]">{card.note}</div>
          </div>
        );
      })}
    </div>
  );
}

export interface LedgerRowItem {
  name: string;
  desc: string;
  value: string;
  tone?: "default" | "accent" | "alert" | "muted";
}

export function LedgerPanel({
  title,
  subtitle,
  rows,
  footer,
}: {
  title: string;
  subtitle: string;
  rows: LedgerRowItem[];
  footer?: React.ReactNode;
}) {
  return (
    <div className="ledger-card flex h-full flex-col justify-between p-5">
      <div>
        <div className="text-[15px] font-medium text-[#1F1B16]">{title}</div>
        <div className="mt-0.5 mb-4 text-[12px] text-[#7B7266]">{subtitle}</div>
        <div>
          {rows.map((row) => {
            const valTone =
              row.tone === "alert"
                ? "text-[#C2410C]"
                : row.tone === "accent"
                  ? "text-[#0F766E]"
                  : row.tone === "muted"
                    ? "text-[#7B7266]"
                    : "text-[#1F1B16]";
            return (
              <div
                key={row.name}
                className="flex items-baseline justify-between gap-3 border-t py-2.5 ledger-hairline"
              >
                <div className="min-w-0">
                  <div className="truncate text-[13px] font-medium text-[#1F1B16]">{row.name}</div>
                  <div className="truncate text-[12px] text-[#7B7266]">{row.desc}</div>
                </div>
                <div className={`font-mono-tabular shrink-0 text-[13px] font-medium ${valTone}`}>
                  {row.value}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {footer ? <div className="mt-3 border-t pt-3 ledger-hairline">{footer}</div> : null}
    </div>
  );
}

export function WorkflowStatusBadge({ status }: { status: WorkflowStatus | string }) {
  const styles: Record<string, string> = {
    Completed: "bg-[#E6F2F0] text-[#0B5550]",
    Scheduled: "bg-[#EFE9DF] text-[#1F1B16]",
    "In Progress": "bg-[#FCEEE8] text-[#C2410C]",
    "Needs Review": "bg-transparent text-[#7B7266] border border-[rgba(31,27,22,0.16)]",
  };
  return (
    <span
      className={`inline-flex items-center rounded-[6px] px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
        styles[status] || styles["Needs Review"]
      }`}
    >
      {status}
    </span>
  );
}

export function ActionBadge({ action }: { action: string }) {
  const styles: Record<string, string> = {
    "Promotion Review": "bg-[#E6F2F0] text-[#0B5550]",
    "Role Rotation": "bg-[#EFE9DF] text-[#1F1B16]",
    "Manager Check-in": "bg-[#FCEEE8] text-[#C2410C]",
    Training: "bg-[#EFE9DF] text-[#5E554A]",
    "Maintain Current Path": "bg-transparent text-[#7B7266] border border-[rgba(31,27,22,0.12)]",
  };
  return (
    <span
      className={`inline-flex items-center rounded-[6px] px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
        styles[action] || "bg-[#EFE9DF] text-[#1F1B16]"
      }`}
    >
      {action}
    </span>
  );
}

export function FilterBar({
  filters,
  options,
  onChange,
  onReset,
  showThreshold = false,
  extra,
}: {
  filters: FilterState;
  options: { departments: string[]; jobRoles: string[]; careerStages: string[] };
  onChange: (next: Partial<FilterState>) => void;
  onReset: () => void;
  showThreshold?: boolean;
  extra?: React.ReactNode;
}) {
  const hasFilters =
    filters.department !== "All" ||
    filters.jobRole !== "All" ||
    filters.careerStage !== "All" ||
    filters.gapThreshold !== 65 || filters.riskCutoff !== 0.35;

  return (
    <details className="fold filters">
      <summary>Filters <span>{[filters.department,filters.jobRole,filters.careerStage].filter(x=>x!=="All").join(" · ") || (filters.roleScope==="department_lead" ? filters.departmentLead : "All employees")}{showThreshold || filters.gapThreshold!==65 ? " · Gap ≥ "+filters.gapThreshold : ""}{filters.riskCutoff!==0.35 ? " · Risk < "+Math.round(filters.riskCutoff*100)+"%" : ""}</span></summary>
    <div className="ledger-card flex flex-wrap items-center gap-3 px-4 py-3">
      {filters.roleScope !== "department_lead" ? (
        <select
          aria-label="Department"
          value={filters.department}
          onChange={(e) => onChange({ department: e.target.value, jobRole: "All" })}
          className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
        >
          <option value="All">All departments</option>
          {options.departments.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      ) : null}

      <select
        aria-label="Job Role"
        value={filters.jobRole}
        onChange={(e) => onChange({ jobRole: e.target.value })}
        className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
      >
        <option value="All">All roles</option>
        {options.jobRoles.map((r) => (
          <option key={r} value={r}>
            {r}
          </option>
        ))}
      </select>

      <select
        aria-label="Career Stage"
        value={filters.careerStage}
        onChange={(e) => onChange({ careerStage: e.target.value })}
        className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
      >
        <option value="All">All career stages</option>
        {options.careerStages.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </select>

      {showThreshold ? (
        <label className="flex items-center gap-2 rounded-[8px] border border-[rgba(31,27,22,0.12)] bg-[#F7F4EE] px-3 py-1.5 text-[12px] text-[#5E554A]">
          <span>Flag threshold</span>
          <input
            type="range"
            min={45}
            max={85}
            step={5}
            value={filters.gapThreshold}
            onChange={(e) => onChange({ gapThreshold: Number(e.target.value) })}
            className="w-24 accent-[#0F766E]"
          />
          <span className="font-mono-tabular font-medium text-[#1F1B16]">{filters.gapThreshold}</span>
        </label>
      ) : null}

      {extra}

      {hasFilters ? (
        <button
          type="button"
          onClick={onReset}
          className="ui-transition ml-auto inline-flex h-9 items-center gap-1.5 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] font-medium text-[#5E554A] hover:bg-[#EFE9DF] hover:text-[#1F1B16]"
        >
          <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />
          Reset filters
        </button>
      ) : null}
    </div>
    </details>
  );
}

export function EmptyState({
  title,
  description,
  onReset,
}: {
  title: string;
  description: string;
  onReset?: () => void;
}) {
  return (
    <div className="ledger-card flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="text-[15px] font-medium text-[#1F1B16]">{title}</div>
      <div className="mt-1 max-w-md text-[13px] text-[#7B7266]">{description}</div>
      {onReset ? (
        <button
          type="button"
          onClick={onReset}
          className="ui-transition mt-4 inline-flex h-9 items-center gap-1.5 rounded-[8px] bg-[#0F766E] px-4 text-[13px] font-medium text-white hover:bg-[#0B5550]"
        >
          Reset active filters
        </button>
      ) : null}
    </div>
  );
}

export function EmployeeTable({
  offset,total,onPage,
  items,
  scoreField = "promotionGapScore",
  scoreLabel = "Gap score",
  onSelectEmployee,
}: {
  offset:number; total:number; onPage:(start:number)=>void;
  items: EmployeeItem[];
  scoreField?: "promotionGapScore" | "opportunityScore";
  scoreLabel?: string;
  onSelectEmployee: (employeeId: string) => void;
}) {
  const top = React.useRef<HTMLDivElement>(null)
  function change(start:number){
    onPage(start)
    top.current?.scrollIntoView({block:"start"})
  }
  const pager = <div className="pager"><span aria-live="polite">{offset+1}–{offset+items.length} of {total.toLocaleString()}</span>
    <button disabled={!offset} onClick={()=>change(offset-10)}>Previous</button>
    <button disabled={offset+items.length>=total} onClick={()=>change(offset+10)}>Next</button>
  </div>
  if (items.length === 0) {
    return (
      <div className="ledger-card p-8 text-center text-[13px] text-[#7B7266]">
        No matching employees in this view
      </div>
    );
  }

  return (
    <div ref={top} className="ledger-card overflow-hidden staff">{pager}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-[13px]">
          <thead>
            <tr className="border-b bg-[#F7F4EE]/70 text-[12px] font-medium text-[#5E554A] ledger-hairline">
              <th className="px-4 py-2.5">ID</th>
              <th className="px-4 py-2.5">Role & department</th>
              <th className="px-4 py-2.5">Tenure</th>
              <th className="px-4 py-2.5">{scoreLabel}</th>
              <th className="px-4 py-2.5">Recommended action</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="w-8 px-3 py-2.5" />
            </tr>
          </thead>
          <tbody>
            {items.map((emp) => {
              const scoreVal = scoreField === "opportunityScore" ? emp.opportunityScore : emp.promotionGapScore;
              const barColor =
                scoreField === "opportunityScore"
                  ? "#0F766E"
                  : emp.promotionGapLevel === "High"
                    ? "#C2410C"
                    : "#7B7266";
              return (
                <tr
                  key={emp.employeeId} tabIndex={0} aria-label={"Open employee "+emp.employeeId} onKeyDown={e=>{if(e.key==="Enter")onSelectEmployee(emp.employeeId)}}
                  onClick={() => onSelectEmployee(emp.employeeId)}
                  className="ui-transition cursor-pointer border-b last:border-b-0 ledger-hairline hover:bg-[#EFE9DF]/65"
                >
                  <td className="font-mono-tabular px-4 py-3 font-medium text-[#1F1B16]">
                    #{emp.employeeId}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-[#1F1B16]">{emp.jobRole}</div>
                    <div className="text-[12px] text-[#7B7266]">
                      {emp.department} · {emp.clusterName}
                    </div>
                  </td>
                  <td className="font-mono-tabular px-4 py-3 text-[#5E554A]">
                    <div>{emp.yearsAtCompany}y co</div>
                    <div className="text-[11px] text-[#7B7266]">{emp.yearsSinceLastPromotion}y promo wait</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#EFE9DF]">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${Math.min(100, Math.max(2, scoreVal))}%`,
                            backgroundColor: barColor,
                          }}
                        />
                      </div>
                      <span className="font-mono-tabular text-[12px] font-medium text-[#1F1B16]">
                        {scoreVal.toFixed(1)}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <ActionBadge action={emp.suggestedAction} />
                  </td>
                  <td className="px-4 py-3">
                    <WorkflowStatusBadge status={emp.workflowStatus} />
                  </td>
                  <td className="px-3 py-3 text-right text-[#7B7266]">
                    <ChevronRight className="inline h-4 w-4" strokeWidth={1.5} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>{items.length>5 && pager}
    </div>
  );
}
