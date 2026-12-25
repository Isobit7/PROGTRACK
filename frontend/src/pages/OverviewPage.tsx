import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { fetchEmployees } from "../api";
import type { EmployeeItem, FilterState, WorkspaceResponse } from "../types";
import {

  EmptyState,
  FilterBar,


} from "../components/LedgerUI";
import { Users, Clock3, ClipboardCheck, ChevronRight } from "lucide-react";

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
      limit: 5,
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

  const k = kpis;
  const n = k.totalInScope;
  const low = n - k.highGapCount - k.mediumGapCount;
  const bands = [
    {label:"High", count:k.highGapCount, color:"#db7651"},
    {label:"Medium", count:k.mediumGapCount, color:"#eac16b"},
    {label:"Low", count:low, color:"#178477"},
  ];
  const roles = [...workspace.roleBacklog].sort((a,b)=>b.highGapCount-a.highGapCount).slice(0,5);
  const format = (v:number)=>v.toLocaleString("en-US");
  const metrics = [
    {name:"Active employees",value:k.activeCount,icon:Users,to:"/career-paths",note:format(n)+" total records"},
    {name:"High promotion gap",value:k.highGapCount,icon:Clock3,to:"/promotion-gaps",note:"Score ≥ "+filters.gapThreshold+" · all records"},
    {name:"Retention reviews",value:k.eligibleRetentionCount,icon:ClipboardCheck,to:"/retention",note:k.eligibleShareActivePct+"% of active employees"},
  ];
  return <div className="home">
    <section className="welcome">
      <h1>Workforce overview</h1>
      <button className="primary" onClick={()=>navigate("/retention")}>Open review queue <ArrowRight size={16}/></button>
    </section>
    <FilterBar filters={filters} options={workspace.filterOptions} onChange={onChangeFilters} onReset={onResetFilters}/>
    <section className="metrics">
      {metrics.map(({name,value,icon:Icon,note,to})=><button key={name} onClick={()=>navigate(to)}>
        <span className="metric-label"><Icon size={17}/>{name}</span>
        <strong>{format(value)}</strong><small>{note}</small>
      </button>)}
    </section>
    <div className="charts">
      <section className="sheet">
        <h2>Promotion gaps</h2><small>Share of all records by score</small>
        <div className="split">
          <div className="ring" aria-hidden="true" style={{background:'conic-gradient(#db7651 0 '+100*k.highGapCount/n+'%, #eac16b 0 '+100*(1-low/n)+'%, #178477 0)'}}>
            <div><b>{format(n)}</b><small>Records</small></div>
          </div>
          <div className="legend">{bands.map(b=><div key={b.label}><i style={{background:b.color}}/>{b.label}<b>{format(b.count)}</b><small>{(100*b.count/n).toFixed(1)}%</small></div>)}</div>
        </div>
      </section>
      <section className="sheet">
        <h2>High gaps by role</h2><small>Select a role to inspect its records</small>
        <div className="bars">{roles.map(r=><button key={r.label} title={r.label} onClick={()=>{
          onChangeFilters({jobRole:r.jobRole,department:r.department});navigate("/promotion-gaps")
        }}><span>{r.jobRole}{roles.some(other=>other.jobRole===r.jobRole && other.department!==r.department)?' · '+r.department:''}</span>
          <i><i style={{width:100*r.highGapCount/Math.max(1,roles[0].highGapCount)+'%'}}/></i><b>{r.highGapCount}</b></button>)}</div>
      </section>
    </div>
    <section className="sheet reviews">
      <div className="welcome"><h2>Priority reviews</h2><button onClick={()=>navigate("/retention")}>View all <ArrowRight size={15}/></button></div>
      {priorityQueue.map(e=><button className="person" key={e.employeeId} onClick={()=>onSelectEmployee(e.employeeId)}>
        <strong>#{e.employeeId}</strong><span>{e.jobRole}</span><span>{e.suggestedAction}</span><span>{e.workflowStatus}</span><ChevronRight size={16}/></button>)}
      {!priorityQueue.length && <small>No reviews to display for this selection.</small>}
    </section>
    <details className="fold"><summary>Workflow status · all records</summary>
      {Object.entries(workspace.workflowProgress).map(([status,count])=><p key={status}>{status} · {format(count)}</p>)}
    </details>
  </div>
}
