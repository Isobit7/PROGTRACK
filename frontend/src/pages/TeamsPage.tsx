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
import { TeamScatterViz, TenureComparisonChart } from "../components/DataViz";

export function TeamsPage({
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
  const [selectedTeam, setSelectedTeam] = useState<string>("All");
  useEffect(()=>{
    if(selectedTeam!=="All" && !workspace.teams.some(t=>t.team===selectedTeam)) setSelectedTeam("All")
  },[selectedTeam,workspace.teams])
  const [totalMatches,setTotalMatches]=useState(0);
  const [teamRoster, setTeamRoster] = useState<EmployeeItem[]>([]);

  const [offset,setOffset] = useState(0);
  const [failed,setFailed] = useState(false);
  useEffect(()=>setOffset(0), [filters, selectedTeam, refreshKey]);
  useEffect(() => {
    let active = true;
    setFailed(false);
    fetchEmployees(filters, {
      team: selectedTeam,
      sortBy: "promotionGapScore",
      sortDir: "desc",
      limit: 10, offset,
    })
      .then((res) => {
        if (active) {setTeamRoster(res.items); setTotalMatches(res.total)}
      })
      .catch(() => {
        if(active) setFailed(true);
        if (active) setTeamRoster([]);
      });
    return () => {
      active = false;
    };
  }, [filters, selectedTeam, refreshKey, offset]);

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
          title="No manager or team data matches current filters"
          description="Widen your cohort selection to view manager tenure signals."
          onReset={onResetFilters}
        />
      </div>
    );
  }

  const signalRows = workspace.managerSignals.map((s) => ({
    name: s.name,
    desc: `${s.note} · ${s.turnoverRatePct.toFixed(1)}% turnover`,
    value: `${s.count.toLocaleString()} (${s.sharePct.toFixed(1)}%)`,
    tone: (s.tone === "alert" ? "alert" : s.tone === "priority" ? "accent" : "default") as
      | "alert"
      | "accent"
      | "default",
  }));

  const firstBand = workspace.managerTenureBands[0];
  const lastBand = workspace.managerTenureBands[workspace.managerTenureBands.length - 1];

  return (
    <div className="space-y-6">
      <div className="border-b pb-4 ledger-hairline">
        <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
          Managers & Team Continuity
        </h1>
        <p className="mt-1 text-[14px] text-[#5E554A]">
          Separates early onboarding vulnerability from long same-manager stagnation · {workspace.teamDefinition}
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
            label: "Teams evaluated",
            value: workspace.teams.length.toLocaleString(),
            note: workspace.teamDefinition,
          },
          {
            label: "Healthy continuity (25–65%)",
            value: kpis.healthyContinuityCount.toLocaleString(),
            note: "Balanced manager continuity supporting progression",
            tone: "accent",
          },
          {
            label: "Early onboarding risk",
            value: kpis.earlyOnboardingRiskCount.toLocaleString(),
            note: "Low manager stability at <= 2 yrs tenure",
            tone: "alert",
          },
          {
            label: "Same-manager stay (>65%)",
            value: kpis.extendedSameManagerCount.toLocaleString(),
            note: "Over 65% of company tenure under one manager",
          },
        ]}
      />

      {/* 2/3 Grouped Tenure Percentage Chart + 1/3 Manager Signals Ledger */}
      <details className="fold analysis"><summary>Manager continuity and team signals</summary>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <TenureComparisonChart
            bands={workspace.managerTenureBands}
            takeaway={
              firstBand && lastBand
                ? `Turnover drops from ${firstBand.turnoverRatePct.toFixed(1)}% (${firstBand.band}) to ${lastBand.turnoverRatePct.toFixed(1)}% (${lastBand.band}), while promotion wait climbs from ${firstBand.avgPromotionWaitPct.toFixed(1)}% to ${lastBand.avgPromotionWaitPct.toFixed(1)}%`
                : undefined
            }
          />
        </div>
        <div>
          <LedgerPanel
            title="Manager continuity signals"
            subtitle="Separates onboarding transition risk from immobility"
            rows={signalRows}
          />
        </div>
      </div>
      </details>

      {/* Interactive Team Bubble Map */}
      <TeamScatterViz
        teams={workspace.teams}
        selectedTeam={selectedTeam}
        onSelectTeam={setSelectedTeam}
      />

      <details className="fold"><summary>Compare team statistics</summary>
      <div className="ledger-card overflow-hidden">
        <div className="flex items-center justify-between border-b px-5 py-3.5 ledger-hairline">
          <h2 className="text-[15px] font-medium text-[#1F1B16]">Team breakdown</h2>
          {selectedTeam !== "All" ? (
            <button
              type="button"
              onClick={() => setSelectedTeam("All")}
              className="text-[12px] font-medium text-[#0F766E] hover:text-[#0B5550]"
            >
              Clear team filter ({selectedTeam})
            </button>
          ) : null}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead>
              <tr className="border-b bg-[#F7F4EE]/70 text-[12px] font-medium text-[#5E554A] ledger-hairline">
                <th className="px-4 py-2.5">Team</th>
                <th className="px-4 py-2.5 text-right">Headcount</th>
                <th className="px-4 py-2.5 text-right">Turnover</th>
                <th className="px-4 py-2.5 text-right">Avg tenure</th>
                <th className="px-4 py-2.5 text-right">Promo wait</th>
                <th className="px-4 py-2.5 text-right">Role stag</th>
                <th className="px-4 py-2.5 text-right">Mgr continuity</th>
              </tr>
            </thead>
            <tbody>
              {workspace.teams.map((t) => (
                <tr
                  key={t.team}
                  onClick={() => setSelectedTeam((cur) => (cur === t.team ? "All" : t.team))}
                  className={`ui-transition cursor-pointer border-b last:border-b-0 ledger-hairline hover:bg-[#EFE9DF]/65 ${
                    selectedTeam === t.team ? "bg-[#E6F2F0]/55" : ""
                  }`}
                >
                  <td className="px-4 py-2.5 font-medium text-[#1F1B16]">{t.team}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right">{t.headcount}</td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#C2410C]">
                    {t.turnoverRatePct.toFixed(1)}%
                  </td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#5E554A]">
                    {t.avgTenure.toFixed(1)}y
                  </td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right">
                    {t.promotionWaitPct.toFixed(1)}%
                  </td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#5E554A]">
                    {t.roleStagnationPct.toFixed(1)}%
                  </td>
                  <td className="font-mono-tabular px-4 py-2.5 text-right text-[#0F766E]">
                    {t.managerContinuityPct.toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      </details>
      <label className="flex flex-wrap gap-3 items-center text-sm">Team
        <select aria-label="Choose team" className="ledger-card p-2" value={selectedTeam} onChange={e=>setSelectedTeam(e.target.value)}>
          <option value="All">All teams</option>
          {workspace.teams.map(t=><option key={t.team}>{t.team}</option>)}
        </select>
      </label>
      <div className="space-y-3">
        <div>
          <h2 className="text-[16px] font-medium text-[#1F1B16]">
            Team employees {selectedTeam !== "All" ? `· ${selectedTeam}` : ""}
          </h2>
          <p className="text-[12px] text-[#7B7266]">
            Select a team above or open an employee profile.
          </p>
        </div>
        {failed ? <p role="alert">Could not load employees. Try refreshing this page.</p> :
        <EmployeeTable offset={offset} total={totalMatches} onPage={setOffset}
          items={teamRoster}
          scoreField="promotionGapScore"
          scoreLabel="Gap score"
          onSelectEmployee={onSelectEmployee}
        />}
      </div>
    </div>
  );
}
