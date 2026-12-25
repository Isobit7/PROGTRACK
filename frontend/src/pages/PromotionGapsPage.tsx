import { useEffect, useState } from "react";
import { fetchEmployees } from "../api";
import type { EmployeeItem, FilterState, WorkspaceResponse } from "../types";
import {
  EmployeeTable,
  EmptyState,
  FilterBar,
  LedgerPanel,
  StatCardGrid,
} from "../components/LedgerUI";
import { HorizontalBarViz } from "../components/DataViz";

export function PromotionGapsPage({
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
  const [actionFilter, setActionFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [tierScope, setTierScope] = useState<"High" | "All">("High");
  const [search, setSearch] = useState("");
  const [queue, setQueue] = useState<EmployeeItem[]>([]);
  const [totalMatches, setTotalMatches] = useState(0);

  const effectiveGapLevel =
    actionFilter !== "All" || statusFilter !== "All" || search.trim() !== "" ? "All" : tierScope;

  const [offset,setOffset] = useState(0);
  const [failed,setFailed] = useState(false);
  useEffect(()=>setOffset(0), [filters, actionFilter, statusFilter, effectiveGapLevel, search, refreshKey]);
  useEffect(() => {
    let active = true;
    setFailed(false);
    fetchEmployees(filters, {
      action: actionFilter,
      workflowStatus: statusFilter,
      search,
      gapLevel: effectiveGapLevel,
      sortBy: "promotionGapScore",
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
  }, [filters, actionFilter, statusFilter, effectiveGapLevel, search, refreshKey, offset]);

  const kpis = workspace.kpis;
  if (!kpis) {
    return (
      <div className="space-y-4">
        <FilterBar
          filters={filters}
          options={workspace.filterOptions}
          onChange={onChangeFilters}
          onReset={onResetFilters}
          showThreshold
        />
        <EmptyState
          title="No promotion gap data matches the active filters"
          description="Adjust your department, role, or threshold filters to view promotion backlogs."
          onReset={onResetFilters}
        />
      </div>
    );
  }

  const roleItems = workspace.roleBacklog.slice(0, 10).map((r) => ({
    id: r.jobRole,
    label: r.jobRole,
    sublabel: r.department,
    value: r.avgGapScore,
    displayValue: `${r.avgGapScore.toFixed(1)} (${r.highGapCount} high)`,
    tone: (r.avgGapScore >= filters.gapThreshold ? "alert" : r.avgGapScore >= 45 ? "accent" : "stone") as
      | "alert"
      | "accent"
      | "stone",
  }));

  const actionRows = workspace.actionBreakdown.map((a) => ({
    name: a.action,
    desc: a.note,
    value: `${a.count.toLocaleString()} (${a.sharePct.toFixed(1)}%)`,
    tone: (a.action === "Promotion Review" ? "accent" : a.action === "Manager Check-in" ? "alert" : "default") as
      | "accent"
      | "alert"
      | "default",
  }));

  const leadRole = workspace.roleBacklog[0];

  return (
    <div className="space-y-6">
      <div className="border-b pb-4 ledger-hairline">
        <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
          Promotion Gap Monitor
        </h1>
        <p className="mt-1 text-[14px] text-[#5E554A]">
          Surfaces stalled job roles and individual employees waiting without advancement or skill investment
        </p>
      </div>

      <FilterBar
        filters={filters}
        options={workspace.filterOptions}
        onChange={onChangeFilters}
        onReset={onResetFilters}
        showThreshold
      />

      <StatCardGrid
        cards={[
          {
            label: `High gap (>=${filters.gapThreshold})`,
            value: kpis.highGapCount.toLocaleString(),
            note: `${kpis.mediumGapCount.toLocaleString()} more in Medium watch tier`,
            tone: "alert",
          },
          {
            label: "Avg promotion gap score",
            value: kpis.avgGapScore.toFixed(1),
            note: "Weighted composite score on 0–100 scale",
          },
          {
            label: "Avg same-role stay",
            value: `${kpis.avgRoleStagnationPct.toFixed(1)}%`,
            note: "Share of company tenure inside current role",
          },
          {
            label: "Urgent training flags",
            value: kpis.highTrainingNeedCount.toLocaleString(),
            note: `${kpis.highTrainingNeedPct.toFixed(1)}% needing training refresh`,
          },
        ]}
      />

      {/* 2/3 Role Chart + 1/3 Actions Ledger */}
      <details className="fold analysis"><summary>Compare roles and suggested actions</summary>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <HorizontalBarViz
            title="Promotion gap score by job role"
            subtitle="Click any role bar to isolate that role in the queue below"
            items={roleItems}
            maxValue={100}
            cutoffValue={filters.gapThreshold}
            cutoffLabel={`Flag cutoff: ${filters.gapThreshold}`}
            selectedId={filters.jobRole === "All" ? null : filters.jobRole}
            onSelect={(role) => onChangeFilters({ jobRole: filters.jobRole === role ? "All" : role })}
            takeaway={
              leadRole
                ? `${leadRole.jobRole} leads backlog severity (${leadRole.avgGapScore.toFixed(1)} avg score, ${leadRole.avgYearsSincePromo.toFixed(1)} avg yrs since promotion)`
                : undefined
            }
          />
        </div>
        <div>
          <LedgerPanel
            title="Recommended HR actions"
            subtitle="Rule-based next steps across active scope"
            rows={actionRows}
          />
        </div>
      </div>
      </details>

      {/* Role Stagnation Table */}
      <details className="fold"><summary>Role-level details</summary>
      <div className="ledger-card overflow-hidden">
        <div className="border-b px-5 py-3.5 ledger-hairline">
          <h2 className="text-[15px] font-medium text-[#1F1B16]">Role-level stagnation summary</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b bg-[#F7F4EE]/70 text-[12px] font-medium text-[#5E554A] ledger-hairline">
                <th className="px-4 py-2.5">Role</th>
                <th className="px-4 py-2.5">Department</th>
                <th className="px-4 py-2.5 text-right">Headcount</th>
                <th className="px-4 py-2.5 text-right">High-gap staff</th>
                <th className="px-4 py-2.5 text-right">Avg gap score</th>
                <th className="px-4 py-2.5 text-right">Avg yrs since promo</th>
                <th className="px-4 py-2.5 text-right">Turnover</th>
              </tr>
            </thead>
            <tbody>
              {workspace.roleBacklog.map((r) => (
                <tr
                  key={r.label}
                  onClick={() => onChangeFilters({ jobRole: filters.jobRole === r.jobRole ? "All" : r.jobRole })}
                  className={`ui-transition cursor-pointer border-b last:border-b-0 ledger-hairline hover:bg-[#EFE9DF]/65 ${
                    filters.jobRole === r.jobRole ? "bg-[#E6F2F0]/55" : ""
                  }`}
                >
                  <td className="px-4 py-2.5 font-medium text-[#1F1B16]">{r.jobRole}</td>
                  <td className="px-4 py-2.5 text-[#5E554A]">{r.department}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right">{r.employees}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#C2410C]">{r.highGapCount}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right font-medium">{r.avgGapScore.toFixed(1)}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#5E554A]">
                    {r.avgYearsSincePromo.toFixed(1)}y
                  </td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#5E554A]">
                    {r.turnoverRatePct.toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      </details>

      {/* High-Gap Employee Work Queue */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[16px] font-medium text-[#1F1B16]">
              {effectiveGapLevel === "High"
                ? `Flagged high-gap queue (score >= ${filters.gapThreshold})`
                : "Filtered employee work queue"}
            </h2>
            <p className="text-[12px] text-[#7B7266]">
              {totalMatches.toLocaleString()} matches · Select a row to review an employee
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Tier scope"
              value={effectiveGapLevel}
              disabled={actionFilter !== "All" || statusFilter !== "All" || search.trim() !== ""}
              onChange={(e) => setTierScope(e.target.value as "High" | "All")}
              className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] outline-none focus:border-[#0F766E] disabled:opacity-60"
            >
              <option value="High">High gap only</option>
              <option value="All">All gap tiers</option>
            </select>
            <select
              aria-label="Filter action"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] outline-none focus:border-[#0F766E]"
            >
              <option value="All">All actions</option>
              {workspace.actionBreakdown.map((a) => (
                <option key={a.action} value={a.action}>
                  {a.action}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] outline-none focus:border-[#0F766E]"
            >
              <option value="All">All statuses</option>
              <option value="Needs Review">Needs Review</option>
              <option value="Scheduled">Scheduled</option>
              <option value="In Progress">In Progress</option>
              <option value="Completed">Completed</option>
            </select>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search"
              className="h-9 w-44 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] outline-none focus:border-[#0F766E]"
            />
          </div>
        </div>

        {failed ? <p role="alert">Could not load employees. Try refreshing this page.</p> :
        <EmployeeTable offset={offset} total={totalMatches} onPage={setOffset}
          items={queue}
          scoreField="promotionGapScore"
          scoreLabel="Gap score"
          onSelectEmployee={onSelectEmployee}
        />}
      </div>
    </div>
  );
}
