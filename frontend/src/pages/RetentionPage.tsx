import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { buildExportUrl, fetchEmployees } from "../api";
import type { EmployeeItem, FilterState, WorkspaceResponse } from "../types";
import {
  EmployeeTable,
  EmptyState,
  FilterBar,
  LedgerPanel,
  StatCardGrid,
} from "../components/LedgerUI";
import { DivergingDriverViz } from "../components/DataViz";

export function RetentionPage({
  workspace,
  filters,
  refreshKey,
  onChangeFilters,
  onResetFilters,
  onSelectEmployee,
}: {
  workspace: WorkspaceResponse;
  filters: FilterState;
  refreshKey: number;
  onChangeFilters: (next: Partial<FilterState>) => void;
  onResetFilters: () => void;
  onSelectEmployee: (id: string) => void;
}) {
  const [eligibleOnly, setEligibleOnly] = useState(true);
  const [search, setSearch] = useState("");
  const [queue, setQueue] = useState<EmployeeItem[]>([]);
  const [totalMatches, setTotalMatches] = useState(0);

  const [offset,setOffset] = useState(0);
  const [failed,setFailed] = useState(false);
  useEffect(()=>setOffset(0), [filters, eligibleOnly, search, refreshKey]);
  useEffect(() => {
    let active = true;
    setFailed(false);
    fetchEmployees(filters, {
      retentionOnly: eligibleOnly,
      activeOnly: !eligibleOnly,
      search,
      sortBy: "opportunityScore",
      sortDir: "desc",
      limit: 10, offset,
    })
      .then((res) => {
        if (!active) return;
        setQueue(res.items);
        setTotalMatches(res.total);
      })
      .catch(() => {
        if(active) setFailed(true);
        if (active) setQueue([]);
      });
    return () => {
      active = false;
    };
  }, [filters, eligibleOnly, search, refreshKey, offset]);

  const kpis = workspace.kpis;
  if (!kpis) {
    return (
      <div className="space-y-4">
        <FilterBar
          filters={filters}
          options={workspace.filterOptions}
          onChange={onChangeFilters}
          onReset={onResetFilters}
        />
        <EmptyState
          title="No retention records match the active filters"
          description="Widen your department or career stage selection to view retainable staff."
          onReset={onResetFilters}
        />
      </div>
    );
  }

  const funnelRows = workspace.retentionFunnel.map((f) => ({
    name: f.label,
    desc: f.note,
    value: `${f.count.toLocaleString()} (${f.sharePct.toFixed(1)}%)`,
    tone: (f.tone === "priority" ? "accent" : f.tone === "alert" ? "alert" : f.tone === "muted" ? "muted" : "default") as
      | "accent"
      | "alert"
      | "muted"
      | "default",
  }));

  const topPos = workspace.retentionDrivers.find((d) => d.direction === "increases_risk");
  const topNeg = workspace.retentionDrivers.find((d) => d.direction === "supports_retention");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b pb-4 ledger-hairline">
        <div>
          <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
            Retention reviews
          </h1>
          <p className="mt-1 text-[14px] text-[#5E554A]">
            Choose an employee to review their suggested next step.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={buildExportUrl("retention", filters)}
            className="ui-transition inline-flex h-9 items-center gap-1.5 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] font-medium text-[#1F1B16] hover:bg-[#EFE9DF]"
          >
            <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
            Priority CSV
          </a>
          <a
            href={buildExportUrl("workforce", filters)}
            className="ui-transition inline-flex h-9 items-center gap-1.5 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] font-medium text-[#5E554A] hover:bg-[#EFE9DF]"
          >
            <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
            Full CSV
          </a>
        </div>
      </div>

      <FilterBar
        filters={filters}
        options={workspace.filterOptions}
        onChange={onChangeFilters}
        onReset={onResetFilters}
        extra={
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 text-[13px] text-[#1F1B16]">
              <input
                type="checkbox"
                checked={eligibleOnly}
                onChange={(e) => setEligibleOnly(e.target.checked)}
                className="h-4 w-4 accent-[#0F766E]"
              />
              Eligible employees only
            </label>
            <label className="flex items-center gap-2 rounded-[8px] border border-[rgba(31,27,22,0.12)] bg-[#F7F4EE] px-3 py-1.5 text-[12px] text-[#5E554A]">
              <span>Max flight risk</span>
              <input
                type="range"
                min={15}
                max={60}
                step={5}
                value={Math.round(filters.riskCutoff * 100)}
                onChange={(e) => onChangeFilters({ riskCutoff: Number(e.target.value) / 100 })}
                className="w-24 accent-[#0F766E]"
              />
              <span className="font-mono-tabular font-medium text-[#1F1B16]">
                {Math.round(filters.riskCutoff * 100)}%
              </span>
            </label>
          </div>
        }
      />

      <StatCardGrid
        cards={[
          {
            label: "Current active staff",
            value: kpis.activeCount.toLocaleString(),
            note: `${kpis.departedCount.toLocaleString()} already departed excluded`,
          },
          {
            label: "Eligible for review",
            value: kpis.eligibleRetentionCount.toLocaleString(),
            note: `${kpis.eligibleShareActivePct.toFixed(1)}% of active staff meet all gates`,
            tone: "accent",
          },
          {
            label: "Avg opportunity score",
            value: kpis.avgOpportunityScore.toFixed(1),
            note: "Engaged, low-risk staff with clear stagnation gap",
          },
          {
            label: "Promotion reviews ready",
            value: kpis.immediatePromotionsCount.toLocaleString(),
            note: "Eligible staff queued for promotion review",
          },
        ]}
      />

      {/* 2/3 Factors Pushing Staff Out vs Supporting Retention + 1/3 Screening Breakdown */}
      <details className="fold analysis"><summary>Screening breakdown and model factors</summary>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {workspace.retentionDrivers.length > 0 ? (
            <DivergingDriverViz
              title="Top factors pushing staff out vs keeping them"
              drivers={workspace.retentionDrivers}
              takeaway={
                topPos && topNeg
                  ? `${topPos.label} raises exit pressure most strongly (${topPos.impact > 0 ? "+" : ""}${topPos.impact.toFixed(2)}), while ${topNeg.label} provides strong retention support`
                  : undefined
              }
            />
          ) : (
            <div className="ledger-card flex h-full items-center justify-center p-8 text-[13px] text-[#7B7266]">
              Factor comparison requires both active and departed records
            </div>
          )}
        </div>
        <div>
          <LedgerPanel
            title="Retention screening breakdown"
            subtitle={`Minimum engagement >= 2.0 / 4.0 · exit risk < ${Math.round(filters.riskCutoff * 100)}%`}
            rows={funnelRows}
          />
        </div>
      </div>
      </details>

      {/* Ranked Retention Work Queue */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[16px] font-medium text-[#1F1B16]">
              {eligibleOnly ? "Priority reviews" : "All active employees ranked"}
            </h2>
            <p className="text-[12px] text-[#7B7266]">
              {totalMatches.toLocaleString()} matches · Select a row to review an employee
            </p>
          </div>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search"
            className="h-9 w-52 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] outline-none focus:border-[#0F766E]"
          />
        </div>

        {failed ? <p role="alert">Could not load employees. Try refreshing this page.</p> :
        <EmployeeTable offset={offset} total={totalMatches} onPage={setOffset}
          items={queue}
          scoreField="opportunityScore"
          scoreLabel="Opportunity score"
          onSelectEmployee={onSelectEmployee}
        />}
      </div>
    </div>
  );
}
