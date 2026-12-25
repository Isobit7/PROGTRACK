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

export function CareerPathsPage({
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
  const [selectedSegment, setSelectedSegment] = useState<string>("All");
  const [search, setSearch] = useState("");
  const [roster, setRoster] = useState<EmployeeItem[]>([]);
  const [totalMatches, setTotalMatches] = useState(0);

  useEffect(() => {
    if (selectedSegment !== "All" && !workspace.segments.some((s) => s.name === selectedSegment)) {
      setSelectedSegment("All");
    }
  }, [workspace.segments, selectedSegment]);

  const [offset,setOffset] = useState(0);
  const [failed,setFailed] = useState(false);
  useEffect(()=>setOffset(0), [filters, selectedSegment, search, refreshKey]);
  useEffect(() => {
    let active = true;
    setFailed(false);
    fetchEmployees(filters, {
      cluster: selectedSegment,
      search,
      sortBy: "promotionGapScore",
      sortDir: "desc",
      limit: 10, offset,
    })
      .then((res) => {
        if (!active) return;
        setRoster(res.items);
        setTotalMatches(res.total);
      })
      .catch(() => {
        if(active) setFailed(true);
        if (active) setRoster([]);
      });
    return () => {
      active = false;
    };
  }, [filters, selectedSegment, search, refreshKey, offset]);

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
          title="No career path data for this filter"
          description="Broaden your filters to inspect workforce segments and turnover patterns."
          onReset={onResetFilters}
        />
      </div>
    );
  }

  const maxTurn = Math.max(25, ...workspace.segments.map((s) => s.turnoverRatePct)) * 1.15;
  const highestSeg = workspace.segments[0];

  const barItems = [...workspace.segments].map((seg, idx) => ({
    id: seg.name,
    label: seg.name,
    sublabel: `${seg.employees.toLocaleString()} staff (${seg.sharePct.toFixed(1)}%)`,
    value: seg.turnoverRatePct,
    displayValue: `${seg.turnoverRatePct.toFixed(1)}% turnover`,
    tone: (idx === 0 ? "alert" : seg.name.includes("Stalled") ? "accent" : "stone") as
      | "alert"
      | "accent"
      | "stone",
  }));

  const cmp = workspace.tenuredComparison;
  const ledgerRows = cmp.metrics.map((m) => ({
    name: m.label,
    desc: `Stayed: ${m.stayedPct.toFixed(1)}%`,
    value: cmp.departedTenuredCount > 0 ? `Left: ${m.leftPct.toFixed(1)}%` : "Left: —",
    tone: (cmp.departedTenuredCount > 0 && m.leftPct > m.stayedPct ? "alert" : "default") as
      | "alert"
      | "default",
  }));

  return (
    <div className="space-y-6">
      <div className="border-b pb-4 ledger-hairline">
        <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
          Career Paths & Bottlenecks
        </h1>
        <p className="mt-1 text-[14px] text-[#5E554A]">
          Groups employees by progression pace, role mobility, training cadence, and manager continuity to isolate why staff leave
        </p>
      </div>

      <FilterBar
        filters={filters}
        options={workspace.filterOptions}
        onChange={onChangeFilters}
        onReset={onResetFilters}
      />

      <StatCardGrid
        cards={[
          {
            label: "Workforce in scope",
            value: kpis.totalInScope.toLocaleString(),
            note: `${kpis.activeCount.toLocaleString()} active · ${kpis.departedCount.toLocaleString()} left`,
          },
          {
            label: "Overall turnover rate",
            value: `${kpis.turnoverRatePct.toFixed(1)}%`,
            note: highestSeg ? `Peaks in ${highestSeg.name} (${highestSeg.turnoverRatePct.toFixed(1)}%)` : "All segments",
            tone: "alert",
          },
          {
            label: "Avg promotion wait",
            value: `${kpis.avgPromotionWaitPct.toFixed(1)}%`,
            note: `${kpis.highGapCount.toLocaleString()} flagged above cutoff ${filters.gapThreshold}`,
          },
          {
            label: "High training need",
            value: `${kpis.highTrainingNeedPct.toFixed(1)}%`,
            note: `${kpis.highTrainingNeedCount.toLocaleString()} employees needing training`,
          },
        ]}
      />

      {/* 2/3 Primary Segment Turnover Chart + 1/3 Tenured Stayed vs Left Ledger */}
      <details className="fold analysis"><summary>Compare turnover and career patterns</summary>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <HorizontalBarViz
            title="Turnover rate across career segments"
            subtitle="Click any segment bar to filter the employee directory below"
            items={barItems}
            maxValue={maxTurn}
            selectedId={selectedSegment === "All" ? null : selectedSegment}
            onSelect={(segName) => setSelectedSegment((cur) => (cur === segName ? "All" : segName))}
            takeaway={
              highestSeg
                ? `${highestSeg.name} exits at ${highestSeg.turnoverRatePct.toFixed(1)}%, compared to steady cohorts averaging lower turnover`
                : undefined
            }
          />
        </div>
        <div>
          <LedgerPanel
            title="Tenured staff (>2 yrs): stayed vs left"
            subtitle={`${cmp.tenuredCount.toLocaleString()} tenured · ${cmp.departedTenuredCount.toLocaleString()} departed`}
            rows={ledgerRows}
          />
        </div>
      </div>
      </details>

      {/* Segment Summary Cards / Table */}
      <details className="fold"><summary>Segment profiles</summary>
      <div className="ledger-card overflow-hidden">
        <div className="border-b px-5 py-3.5 ledger-hairline">
          <h2 className="text-[15px] font-medium text-[#1F1B16]">Segment profiles summary</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b bg-[#F7F4EE]/70 text-[12px] font-medium text-[#5E554A] ledger-hairline">
                <th className="px-4 py-2.5">Career segment</th>
                <th className="px-4 py-2.5">Profile</th>
                <th className="px-4 py-2.5 text-right">Headcount</th>
                <th className="px-4 py-2.5 text-right">Turnover</th>
                <th className="px-4 py-2.5 text-right">Avg tenure</th>
                <th className="px-4 py-2.5 text-right">Promo wait</th>
                <th className="px-4 py-2.5 text-right">Mgr continuity</th>
              </tr>
            </thead>
            <tbody>
              {workspace.segments.map((seg) => (
                <tr
                  key={seg.name}
                  onClick={() => setSelectedSegment((cur) => (cur === seg.name ? "All" : seg.name))}
                  className={`ui-transition cursor-pointer border-b last:border-b-0 ledger-hairline hover:bg-[#EFE9DF]/65 ${
                    selectedSegment === seg.name ? "bg-[#E6F2F0]/55" : ""
                  }`}
                >
                  <td className="px-4 py-3 font-medium text-[#1F1B16]">{seg.name}</td>
                  <td className="px-4 py-3 text-[#5E554A]">{seg.description}</td>
                  <td className="font-mono-tabular px-4 py-3 text-right text-[#1F1B16]">
                    {seg.employees.toLocaleString()}
                  </td>
                  <td className="font-mono-tabular px-4 py-3 text-right text-[#C2410C]">
                    {seg.turnoverRatePct.toFixed(1)}%
                  </td>
                  <td className="font-mono-tabular px-4 py-3 text-right text-[#5E554A]">
                    {seg.avgTenure.toFixed(1)}y
                  </td>
                  <td className="font-mono-tabular px-4 py-3 text-right text-[#1F1B16]">
                    {seg.avgPromotionWaitPct.toFixed(1)}%
                  </td>
                  <td className="font-mono-tabular px-4 py-3 text-right text-[#5E554A]">
                    {seg.avgManagerContinuityPct.toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      </details>

      {/* Segment Employee Directory */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[16px] font-medium text-[#1F1B16]">
              Employee roster {selectedSegment !== "All" ? `· ${selectedSegment}` : ""}
            </h2>
            <p className="text-[12px] text-[#7B7266]">
              {totalMatches.toLocaleString()} matches · Select a row to review an employee
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              aria-label="Filter segment"
              value={selectedSegment}
              onChange={(e) => setSelectedSegment(e.target.value)}
              className="h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
            >
              <option value="All">All segments</option>
              {workspace.segments.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search"
              className="h-9 w-48 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
            />
          </div>
        </div>

        {failed ? <p role="alert">Could not load employees. Try refreshing this page.</p> :
        <EmployeeTable offset={offset} total={totalMatches} onPage={setOffset}
          items={roster}
          scoreField="promotionGapScore"
          scoreLabel="Gap score"
          onSelectEmployee={onSelectEmployee}
        />}
      </div>
    </div>
  );
}
