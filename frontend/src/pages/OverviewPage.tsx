import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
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

export function OverviewPage({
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
  const navigate = useNavigate();
  const [priorityQueue, setPriorityQueue] = useState<EmployeeItem[]>([]);

  useEffect(() => {
    let active = true;
    fetchEmployees(filters, {
      retentionOnly: true,
      sortBy: "opportunityScore",
      sortDir: "desc",
      limit: 10,
    })
      .then((res) => {
        if (active) setPriorityQueue(res.items);
      })
      .catch(() => {
        if (active) setPriorityQueue([]);
      });
    return () => {
      active = false;
    };
  }, [filters, refreshKey]);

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
          title="No employees match the active filters"
          description="Widen your department, role, or career stage selection to inspect progression signals."
          onReset={onResetFilters}
        />
      </div>
    );
  }

  const wf = workspace.workflowProgress;
  const trackedDone = (wf.Scheduled || 0) + (wf["In Progress"] || 0) + (wf.Completed || 0);

  const topRoles = workspace.roleBacklog.slice(0, 7).map((r) => ({
    id: r.jobRole,
    label: r.jobRole,
    sublabel: r.department,
    value: r.avgGapScore,
    displayValue: `${r.avgGapScore.toFixed(1)} · ${r.highGapCount} flagged`,
    tone: (r.avgGapScore >= filters.gapThreshold ? "alert" : r.avgGapScore >= 45 ? "accent" : "stone") as
      | "alert"
      | "accent"
      | "stone",
  }));

  const wfRows = [
    { name: "Needs Review", desc: "Awaiting manager triage", value: `${(wf["Needs Review"] || 0).toLocaleString()}`, tone: "muted" as const },
    { name: "Scheduled", desc: "1:1 check-in or review booked", value: `${(wf.Scheduled || 0).toLocaleString()}`, tone: "default" as const },
    { name: "In Progress", desc: "Active rotation or training plan", value: `${(wf["In Progress"] || 0).toLocaleString()}`, tone: "alert" as const },
    { name: "Completed", desc: "Intervention logged complete", value: `${(wf.Completed || 0).toLocaleString()}`, tone: "accent" as const },
  ];

  const leadRole = workspace.roleBacklog[0];

  return (
    <div className="space-y-6">
      {/* Quiet Header */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b pb-4 ledger-hairline">
        <div>
          <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
            Workforce Progression Overview
          </h1>
          <p className="mt-1 text-[14px] text-[#5E554A]">
            Pinpoints structural promotion delays, stalled roles, and priority retention candidates ready for manager follow-up
          </p>
        </div>
        <button
          type="button"
          onClick={() => navigate("/retention")}
          className="ui-transition inline-flex h-9 items-center gap-2 rounded-[8px] bg-[#0F766E] px-4 text-[13px] font-medium text-white hover:bg-[#0B5550]"
        >
          Open retention queue
          <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
        </button>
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
            label: "Active workforce",
            value: kpis.activeCount.toLocaleString(),
            note: `${kpis.departedCount.toLocaleString()} historical departures (${kpis.turnoverRatePct.toFixed(1)}% turnover)`,
          },
          {
            label: "High promotion backlog",
            value: kpis.highGapCount.toLocaleString(),
            note: `Score >= ${filters.gapThreshold} · avg wait ${kpis.avgPromotionWaitPct.toFixed(1)}% of tenure`,
            tone: "alert",
          },
          {
            label: "Priority retainable staff",
            value: kpis.eligibleRetentionCount.toLocaleString(),
            note: `${kpis.eligibleShareActivePct.toFixed(1)}% of active staff · engaged and stagnant`,
            tone: "accent",
          },
          {
            label: "Tracked interventions",
            value: trackedDone.toLocaleString(),
            note: `${wf.Completed || 0} completed · ${wf.Scheduled || 0} scheduled`,
          },
        ]}
      />

      {/* 2/3 Primary Bottleneck Chart + 1/3 Action Tracker Ledger */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <HorizontalBarViz
            title="Highest promotion backlog by role"
            subtitle="Click any role bar to jump straight to flagged staff in Promotion Gaps"
            items={topRoles}
            maxValue={100}
            cutoffValue={filters.gapThreshold}
            cutoffLabel={`Flag cutoff: ${filters.gapThreshold}`}
            onSelect={(role) => {
              onChangeFilters({ jobRole: role });
              navigate("/promotion-gaps");
            }}
            takeaway={
              leadRole
                ? `${leadRole.jobRole} (${leadRole.department}) carries the steepest promotion delay at ${leadRole.avgGapScore.toFixed(1)} avg score`
                : undefined
            }
          />
        </div>
        <div>
          <LedgerPanel
            title="HR action workflow"
            subtitle="Live intervention status persisted across reviews"
            rows={wfRows}
            footer={
              <button
                type="button"
                onClick={() => navigate("/promotion-gaps")}
                className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#0F766E] hover:text-[#0B5550]"
              >
                Inspect full action queue
                <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.5} />
              </button>
            }
          />
        </div>
      </div>

      {/* Actionable Work Queue */}
      <div>
        <div className="mb-3 flex items-baseline justify-between gap-2">
          <div>
            <h2 className="text-[16px] font-medium text-[#1F1B16]">Top priority retention candidates</h2>
            <p className="text-[13px] text-[#7B7266]">
              Click any row to inspect career timeline and log manager actions
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/retention")}
            className="text-[13px] font-medium text-[#0F766E] hover:text-[#0B5550]"
          >
            View all {kpis.eligibleRetentionCount.toLocaleString()}
          </button>
        </div>

        <EmployeeTable
          items={priorityQueue}
          scoreField="opportunityScore"
          scoreLabel="Opportunity score"
          onSelectEmployee={onSelectEmployee}
        />
      </div>
    </div>
  );
}
