import { useEffect, useState } from "react";
import { X, Check, Clock } from "lucide-react";
import { fetchDossier, updateEmployeeAction } from "../api";
import type { EmployeeDossier, FilterState, WorkflowStatus } from "../types";
import { ActionBadge } from "./LedgerUI";

const STATUS_OPTIONS: WorkflowStatus[] = [
  "Needs Review",
  "Scheduled",
  "In Progress",
  "Completed",
];

export function EmployeeDossierDrawer({
  employeeId,
  filters,
  onClose,
  onSaved,
}: {
  employeeId: string | null;
  filters: FilterState;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [dossier, setDossier] = useState<EmployeeDossier | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [status, setStatus] = useState<WorkflowStatus>("Needs Review");
  const [owner, setOwner] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedFlag, setSavedFlag] = useState(false);

  useEffect(() => {
    if (!employeeId) return;
    let active = true;
    setLoading(true);
    setError(null);
    setSavedFlag(false);
    fetchDossier(employeeId, filters)
      .then((data) => {
        if (!active) return;
        setDossier(data);
        setStatus(data.workflowStatus || "Needs Review");
        setOwner(data.workflowOwner || "");
        setNotes(data.workflowNotes || "");
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Could not load dossier");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [employeeId, filters.gapThreshold, filters.riskCutoff]);

  useEffect(() => {
    if (!employeeId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [employeeId, onClose]);

  if (!employeeId) return null;

  async function handleSave() {
    if (!dossier) return;
    setSaving(true);
    setSavedFlag(false);
    try {
      await updateEmployeeAction(dossier.employeeId, { status, owner, notes });
      setSavedFlag(true);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save workflow state");
    } finally {
      setSaving(false);
    }
  }

  const maxYears = Math.max(1, dossier?.yearsAtCompany ?? 1);
  const rolePct = Math.min(100, ((dossier?.yearsInCurrentRole ?? 0) / maxYears) * 100);
  const promoPct = Math.min(100, ((dossier?.yearsSinceLastPromotion ?? 0) / maxYears) * 100);
  const mgrPct = Math.min(100, ((dossier?.yearsWithCurrManager ?? 0) / maxYears) * 100);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#1F1B16]/25 backdrop-blur-[1px]" onClick={onClose}>
      <aside
        className="drawer-enter flex h-full w-full max-w-[500px] flex-col border-l bg-[#FDFBF7] shadow-[-12px_0_32px_rgba(31,27,22,0.08)] ledger-hairline"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b px-6 py-5 ledger-hairline">
          <div>
            <div className="font-mono-tabular text-[12px] text-[#7B7266]">Employee #{employeeId}</div>
            <h2 className="mt-0.5 text-[18px] font-medium text-[#1F1B16]">
              {dossier ? dossier.jobRole : "Loading dossier"}
            </h2>
            {dossier ? (
              <div className="mt-1 text-[13px] text-[#5E554A]">
                {dossier.department} · {dossier.careerStage} · {dossier.clusterName}
              </div>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="ui-transition rounded-[8px] border border-[rgba(31,27,22,0.12)] p-1.5 text-[#5E554A] hover:bg-[#EFE9DF] hover:text-[#1F1B16]"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {loading ? (
            <div className="text-[13px] text-[#7B7266]">Loading personnel metrics...</div>
          ) : error ? (
            <div className="rounded-[8px] border border-[#C2410C]/30 bg-[#FCEEE8] px-4 py-3 text-[13px] text-[#C2410C]">
              {error}
            </div>
          ) : dossier ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border bg-[#F7F4EE] px-4 py-3 ledger-hairline">
                <div>
                  <div className="text-[12px] text-[#7B7266]">Recommended next step</div>
                  <div className="mt-1">
                    <ActionBadge action={dossier.suggestedAction} />
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[12px] text-[#7B7266]">Retention pool</div>
                  <div className="font-mono-tabular mt-0.5 text-[13px] font-medium text-[#1F1B16]">
                    {dossier.retentionEligible ? "Priority retainable" : dossier.retentionStatus}
                  </div>
                </div>
              </div>

              <p className="text-[13px] leading-relaxed text-[#5E554A]">{dossier.actionRationale}</p>

              {/* Career Tenure Timeline Bars */}
              <div className="rounded-[10px] border bg-[#FDFBF7] p-4 ledger-hairline space-y-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-[13px] font-medium text-[#1F1B16]">Career tenure timeline</span>
                  <span className="font-mono-tabular text-[12px] text-[#7B7266]">
                    {dossier.yearsAtCompany} yrs total at company
                  </span>
                </div>

                {[
                  {
                    label: "Since last promotion",
                    val: `${dossier.yearsSinceLastPromotion} yrs`,
                    pct: promoPct,
                    color: dossier.promotionGapLevel === "High" ? "#C2410C" : "#0F766E",
                  },
                  {
                    label: "In current role",
                    val: `${dossier.yearsInCurrentRole} yrs`,
                    pct: rolePct,
                    color: "#5E554A",
                  },
                  {
                    label: "With current manager",
                    val: `${dossier.yearsWithCurrManager} yrs`,
                    pct: mgrPct,
                    color: "#A59B8C",
                  },
                ].map((bar) => (
                  <div key={bar.label}>
                    <div className="mb-1 flex justify-between text-[12px]">
                      <span className="text-[#5E554A]">{bar.label}</span>
                      <span className="font-mono-tabular text-[#1F1B16]">{bar.val}</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-[4px] bg-[#EFE9DF]">
                      <div
                        className="h-full rounded-[4px]"
                        style={{ width: `${Math.max(4, bar.pct)}%`, backgroundColor: bar.color }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              {/* Structured Metrics Grid */}
              <div className="grid grid-cols-2 gap-3">
                {[
                  { label: "Promotion gap score", val: `${dossier.promotionGapScore.toFixed(1)} / 100` },
                  { label: "Opportunity score", val: `${dossier.opportunityScore.toFixed(1)} / 100` },
                  { label: "Predicted exit risk", val: `${dossier.flightRiskPct.toFixed(1)}%` },
                  { label: "Engagement avg", val: `${dossier.engagementAvg.toFixed(2)} / 4.0` },
                  { label: "Trainings last year", val: `${dossier.trainingTimesLastYear} (${dossier.trainingNeedLevel} need)` },
                  { label: "Overtime", val: String(dossier.overTime ?? "N/A") },
                ].map((m) => (
                  <div key={m.label} className="rounded-[8px] border bg-[#F7F4EE]/60 px-3 py-2.5 ledger-hairline">
                    <div className="text-[11px] text-[#7B7266]">{m.label}</div>
                    <div className="font-mono-tabular mt-0.5 text-[13px] font-medium text-[#1F1B16]">{m.val}</div>
                  </div>
                ))}
              </div>

              {/* Persisted HR Intervention Workflow Form */}
              <div className="border-t pt-5 ledger-hairline space-y-3">
                <div className="flex items-center justify-between">
                  <div className="text-[14px] font-medium text-[#1F1B16]">HR action tracking</div>
                  {savedFlag ? (
                    <span className="inline-flex items-center gap-1 text-[12px] font-medium text-[#0F766E]">
                      <Check className="h-3.5 w-3.5" strokeWidth={1.8} />
                      Saved
                    </span>
                  ) : dossier.workflowUpdatedAt ? (
                    <span className="font-mono-tabular inline-flex items-center gap-1 text-[11px] text-[#7B7266]">
                      <Clock className="h-3 w-3" strokeWidth={1.5} />
                      Updated
                    </span>
                  ) : null}
                </div>

                <div>
                  <div className="mb-1.5 text-[12px] text-[#5E554A]">Workflow status</div>
                  <div className="grid grid-cols-2 gap-2">
                    {STATUS_OPTIONS.map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => setStatus(opt)}
                        className={`ui-transition h-8 rounded-[8px] border text-[12px] font-medium ${
                          status === opt
                            ? "border-[#0F766E] bg-[#E6F2F0] text-[#0B5550]"
                            : "border-[rgba(31,27,22,0.14)] bg-[#FDFBF7] text-[#5E554A] hover:bg-[#EFE9DF]"
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-[12px] text-[#5E554A]">Assigned owner / HRBP</label>
                  <input
                    type="text"
                    value={owner}
                    onChange={(e) => setOwner(e.target.value)}
                    placeholder="Manager or HR partner name"
                    className="h-9 w-full rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-[12px] text-[#5E554A]">Manager notes</label>
                  <textarea
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Log 1:1 discussion points, rotation options, or promotion readiness"
                    className="w-full rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] p-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
                  />
                </div>
              </div>
            </>
          ) : null}
        </div>

        {dossier ? (
          <div className="flex items-center justify-end gap-2 border-t bg-[#F7F4EE] px-6 py-3.5 ledger-hairline">
            <button
              type="button"
              onClick={onClose}
              className="ui-transition h-9 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-4 text-[13px] font-medium text-[#5E554A] hover:bg-[#EFE9DF]"
            >
              Close
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="ui-transition h-9 rounded-[8px] bg-[#0F766E] px-4 text-[13px] font-medium text-white hover:bg-[#0B5550] disabled:opacity-60"
            >
              {saving ? "Saving..." : "Save action plan"}
            </button>
          </div>
        ) : null}
      </aside>
    </div>
  );
}
