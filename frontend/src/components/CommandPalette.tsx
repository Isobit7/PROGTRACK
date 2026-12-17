import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Search, ArrowRight, User, Compass, SlidersHorizontal } from "lucide-react";
import { fetchEmployees } from "../api";
import type { EmployeeItem, FilterState } from "../types";

const NAV_COMMANDS = [
  { label: "Executive Overview", path: "/", meta: "Summary & action tracker" },
  { label: "Career Paths & Bottlenecks", path: "/career-paths", meta: "Segments & why staff leave" },
  { label: "Promotion Gap Monitor", path: "/promotion-gaps", meta: "Delayed roles & action queue" },
  { label: "Retention Opportunity", path: "/retention", meta: "Priority active staff to retain" },
  { label: "Managers & Teams", path: "/teams", meta: "Manager continuity & team signals" },
  { label: "Settings · Methodology & Data", path: "/settings", meta: "CSV import, ML metrics & reports" },
];

export function CommandPalette({
  open,
  filters,
  onClose,
  onSelectEmployee,
  onQuickFilter,
}: {
  open: boolean;
  filters: FilterState;
  onClose: () => void;
  onSelectEmployee: (id: string) => void;
  onQuickFilter: (next: Partial<FilterState>, navigateTo?: string) => void;
}) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<EmployeeItem[]>([]);

  useEffect(() => {
    if (!open) {
      setQuery("");
      setMatches([]);
      return;
    }
    const q = query.trim();
    if (!q) {
      setMatches([]);
      return;
    }
    const timer = window.setTimeout(() => {
      fetchEmployees(filters, { search: q, limit: 6 })
        .then((res) => setMatches(res.items))
        .catch(() => setMatches([]));
    }, 150);
    return () => window.clearTimeout(timer);
  }, [open, query, filters]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const filteredNav = NAV_COMMANDS.filter((n) =>
    n.label.toLowerCase().includes(query.trim().toLowerCase()) ||
    n.meta.toLowerCase().includes(query.trim().toLowerCase()),
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-[#1F1B16]/25 px-4 pt-[12vh] backdrop-blur-[1px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[560px] overflow-hidden rounded-[12px] border bg-[#FDFBF7] shadow-[0_16px_48px_rgba(31,27,22,0.12)] ledger-hairline"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b px-4 py-3 ledger-hairline">
          <Search className="h-4 w-4 text-[#7B7266]" strokeWidth={1.5} />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search employee ID, role, department, or jump to view"
            className="w-full bg-transparent text-[14px] text-[#1F1B16] placeholder-[#7B7266] outline-none"
          />
          <kbd className="font-mono-tabular rounded-[4px] border border-[rgba(31,27,22,0.14)] bg-[#F7F4EE] px-1.5 py-0.5 text-[11px] text-[#7B7266]">
            ESC
          </kbd>
        </div>

        <div className="max-h-[400px] overflow-y-auto p-2 space-y-3">
          {matches.length > 0 ? (
            <div>
              <div className="px-2.5 py-1 text-[11px] font-medium text-[#7B7266]">Employees</div>
              {matches.map((emp) => (
                <button
                  key={emp.employeeId}
                  type="button"
                  onClick={() => {
                    onSelectEmployee(emp.employeeId);
                    onClose();
                  }}
                  className="ui-transition flex w-full items-center justify-between rounded-[8px] px-3 py-2 text-left hover:bg-[#EFE9DF]"
                >
                  <span className="flex items-center gap-2.5">
                    <User className="h-4 w-4 text-[#5E554A]" strokeWidth={1.5} />
                    <span>
                      <span className="font-mono-tabular text-[13px] font-medium text-[#1F1B16]">
                        #{emp.employeeId}
                      </span>
                      <span className="ml-2 text-[13px] text-[#1F1B16]">{emp.jobRole}</span>
                      <span className="ml-2 text-[12px] text-[#7B7266]">{emp.department}</span>
                    </span>
                  </span>
                  <span className="font-mono-tabular text-[12px] text-[#0F766E]">
                    Gap {emp.promotionGapScore.toFixed(1)}
                  </span>
                </button>
              ))}
            </div>
          ) : null}

          {filteredNav.length > 0 ? (
            <div>
              <div className="px-2.5 py-1 text-[11px] font-medium text-[#7B7266]">Navigate</div>
              {filteredNav.map((item) => (
                <button
                  key={item.path}
                  type="button"
                  onClick={() => {
                    navigate(item.path);
                    onClose();
                  }}
                  className="ui-transition flex w-full items-center justify-between rounded-[8px] px-3 py-2 text-left hover:bg-[#EFE9DF]"
                >
                  <span className="flex items-center gap-2.5">
                    <Compass className="h-4 w-4 text-[#5E554A]" strokeWidth={1.5} />
                    <span>
                      <span className="text-[13px] font-medium text-[#1F1B16]">{item.label}</span>
                      <span className="ml-2 text-[12px] text-[#7B7266]">{item.meta}</span>
                    </span>
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-[#7B7266]" strokeWidth={1.5} />
                </button>
              ))}
            </div>
          ) : null}

          <div>
            <div className="px-2.5 py-1 text-[11px] font-medium text-[#7B7266]">Quick slices</div>
            <button
              type="button"
              onClick={() => {
                onQuickFilter({ department: "Sales", careerStage: "All" }, "/promotion-gaps");
                onClose();
              }}
              className="ui-transition flex w-full items-center gap-2.5 rounded-[8px] px-3 py-2 text-left text-[13px] text-[#1F1B16] hover:bg-[#EFE9DF]"
            >
              <SlidersHorizontal className="h-4 w-4 text-[#5E554A]" strokeWidth={1.5} />
              Focus Sales department promotion backlog
            </button>
            <button
              type="button"
              onClick={() => {
                onQuickFilter({ gapThreshold: 65, riskCutoff: 0.35 }, "/retention");
                onClose();
              }}
              className="ui-transition flex w-full items-center gap-2.5 rounded-[8px] px-3 py-2 text-left text-[13px] text-[#1F1B16] hover:bg-[#EFE9DF]"
            >
              <SlidersHorizontal className="h-4 w-4 text-[#5E554A]" strokeWidth={1.5} />
              Open retention priority window
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
