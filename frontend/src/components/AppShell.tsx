import React, { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  TrendingUp,
  Clock,
  ShieldCheck,
  Users,
  Sliders,
  Search,
  PanelLeftClose,
  PanelLeftOpen,
  Bookmark,
  Trash2,
} from "lucide-react";
import type { FilterState, RoleScope, SavedView } from "../types";

const PRIMARY_NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/career-paths", label: "Career paths", icon: TrendingUp },
  { to: "/promotion-gaps", label: "Promotion gaps", icon: Clock },
  { to: "/retention", label: "Review queue", icon: ShieldCheck },
  { to: "/teams", label: "Managers & teams", icon: Users },
];

export function AppShell({
  activeDataset,
  filteredCount,
  totalEmployees,
  departments,
  filters,
  savedViews,
  onChangeFilters,
  onOpenCommandPalette,
  onSaveView,
  onDeleteView,
  onApplySavedView,
  children,
}: {
  activeDataset: string;
  filteredCount: number;
  totalEmployees: number;
  departments: string[];
  filters: FilterState;
  savedViews: SavedView[];
  onChangeFilters: (next: Partial<FilterState>) => void;
  onOpenCommandPalette: () => void;
  onSaveView: (name: string, page: string) => void;
  onDeleteView: (id: number) => void;
  onApplySavedView: (view: SavedView) => void;
  children: React.ReactNode;
}) {
  const [collapsed, setCollapsed] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth < 960 : false,
  );
  const [viewsOpen, setViewsOpen] = useState(false);
  const [newViewName, setNewViewName] = useState("");
  const viewsMenuRef = useRef<HTMLDivElement>(null);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (!viewsOpen) return;
    const onOutside = (e: MouseEvent) => {
      if (viewsMenuRef.current && !viewsMenuRef.current.contains(e.target as Node)) {
        setViewsOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, [viewsOpen]);

  const currentNav = [...PRIMARY_NAV, { to: "/settings", label: "Data & reports", icon: Sliders }].find(
    (item) => item.to === location.pathname,
  );

  function handleCreateView(e: React.FormEvent) {
    e.preventDefault();
    if (!newViewName.trim()) return;
    onSaveView(newViewName.trim(), location.pathname);
    setNewViewName("");
  }

  useEffect(()=>{
    window.scrollTo(0,0)
    if(window.innerWidth<960) setCollapsed(true)
    setViewsOpen(false)
  },[location.pathname])
  useEffect(()=>{
    const close=(e:KeyboardEvent)=>{if(e.key==="Escape"){setViewsOpen(false);if(window.innerWidth<960)setCollapsed(true)}}
    window.addEventListener("keydown",close)
    return ()=>window.removeEventListener("keydown",close)
  },[])
  return (
    <div className="flex min-h-screen bg-[#F7F4EE] text-[#1F1B16]">
      {/* Quiet Collapsible Left Rail */}
      {!collapsed && <button className="veil" aria-label="Close menu" onClick={()=>setCollapsed(true)}/>}
      <aside data-closed={collapsed}
        className={`rail ui-transition sticky top-0 flex h-screen shrink-0 flex-col justify-between border-r bg-[#FDFBF7] ledger-hairline ${
          collapsed ? "w-[68px]" : "w-[224px]"
        }`}
      >
        <div className="px-3 py-5">
          {/* Flat geometric wordmark (zero gradients, zero emoji) */}
          <div className="flex items-center justify-between px-2 pb-4 border-b ledger-hairline">
            <div className="flex items-center gap-3 overflow-hidden">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none" className="shrink-0" aria-hidden="true">
                <rect x="2" y="10" width="3.5" height="8" rx="1" fill="#CFC7BA" />
                <rect x="8.25" y="6" width="3.5" height="12" rx="1" fill="#5E554A" />
                <rect x="14.5" y="2" width="3.5" height="16" rx="1" fill="#0F766E" />
              </svg>
              {!collapsed ? (
                <div className="min-w-0">
                  <div className="text-[15px] font-semibold tracking-tight text-[#1F1B16]">ProgTrack</div>
                  <div className="truncate text-[11px] text-[#7B7266]">People analytics</div>
                </div>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => setCollapsed((v) => !v)}
              aria-label="Toggle sidebar"
              className="ui-transition rounded-[6px] p-1 text-[#7B7266] hover:bg-[#EFE9DF] hover:text-[#1F1B16]"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" strokeWidth={1.5} />
              ) : (
                <PanelLeftClose className="h-4 w-4" strokeWidth={1.5} />
              )}
            </button>
          </div>

          <nav className="mt-5 space-y-1">
            {PRIMARY_NAV.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to} aria-label={item.label} title={item.label}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `ui-transition flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-[14px] font-medium ${
                      isActive
                        ? "bg-[#EFE9DF] text-[#1F1B16]"
                        : "text-[#5E554A] hover:bg-[#EFE9DF]/60 hover:text-[#1F1B16]"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" strokeWidth={1.5} />
                  {!collapsed ? <span className="truncate">{item.label}</span> : null}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="border-t px-3 py-4 ledger-hairline space-y-3">
          {!collapsed ? (
            <div className="rounded-[8px] border bg-[#F7F4EE]/70 p-2.5 ledger-hairline space-y-2">
              <div className="text-[11px] font-medium text-[#7B7266]">Workspace view</div>
              <select
                aria-label="Workspace Perspective"
                value={filters.roleScope}
                onChange={(e) => {
                  const nextScope = e.target.value as RoleScope;
                  onChangeFilters({
                    roleScope: nextScope,
                    departmentLead: nextScope === "department_lead" ? departments[0] || "" : "",
                    department: "All", jobRole:"All",
                  });
                }}
                className="h-8 w-full rounded-[6px] border border-[rgba(31,27,22,0.14)] bg-[#FDFBF7] px-2 text-[12px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
              >
                <option value="hr_leadership">HR Leadership (All org)</option>
                <option value="department_lead">Department Lead view</option>
              </select>

              {filters.roleScope === "department_lead" && departments.length > 0 ? (
                <select
                  aria-label="Department Lead Scope"
                  value={filters.departmentLead || departments[0]}
                  onChange={(e) => onChangeFilters({ departmentLead: e.target.value, jobRole:"All" })}
                  className="h-8 w-full rounded-[6px] border border-[rgba(31,27,22,0.14)] bg-[#FDFBF7] px-2 text-[12px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
                >
                  {departments.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              ) : null}
            </div>
          ) : null}

          <NavLink
            to="/settings" aria-label="Data and reports"
            className={({ isActive }) =>
              `ui-transition flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-[13px] font-medium ${
                isActive
                  ? "bg-[#EFE9DF] text-[#1F1B16]"
                  : "text-[#7B7266] hover:bg-[#EFE9DF]/60 hover:text-[#1F1B16]"
              }`
            }
          >
            <Sliders className="h-4 w-4 shrink-0" strokeWidth={1.5} />
            {!collapsed ? <span className="truncate">Data & reports</span> : null}
          </NavLink>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b bg-[#F7F4EE]/95 px-6 backdrop-blur-sm ledger-hairline lg:px-8">
          <div className="flex items-center gap-3 min-w-0">
            <button className="mobileMenu" aria-label="Open menu" onClick={()=>setCollapsed(false)}><PanelLeftOpen size={21}/></button>
            <span className="desktopTitle text-[14px] font-medium text-[#1F1B16]">
              {currentNav?.label || "PROGTRACK"}
            </span>
            <span className="desktopTitle text-[rgba(31,27,22,0.22)]">/</span>
            <span className="font-mono-tabular truncate text-[12px] text-[#7B7266]">
              {activeDataset} · {filteredCount.toLocaleString()} of {totalEmployees.toLocaleString()}
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Saved Views Popover */}
            <div className="relative" ref={viewsMenuRef}>
              <button
                type="button"
                aria-label="Saved views" onClick={() => setViewsOpen((v) => !v)}
                className="ui-transition inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-[rgba(31,27,22,0.14)] bg-[#FDFBF7] px-3 text-[12px] font-medium text-[#5E554A] hover:bg-[#EFE9DF] hover:text-[#1F1B16]"
              >
                <Bookmark className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>Saved views ({savedViews.length})</span>
              </button>

              {viewsOpen ? (
                <div className="absolute right-0 mt-2 w-72 rounded-[12px] border bg-[#FDFBF7] p-3 shadow-[0_12px_32px_rgba(31,27,22,0.10)] ledger-hairline">
                  <div className="mb-2 text-[12px] font-medium text-[#1F1B16]">Save current filters</div>
                  <form onSubmit={handleCreateView} className="flex gap-1.5">
                    <input
                      type="text"
                      value={newViewName}
                      onChange={(e) => setNewViewName(e.target.value)}
                      placeholder="View name"
                      className="h-8 flex-1 rounded-[6px] border border-[rgba(31,27,22,0.16)] bg-[#F7F4EE] px-2.5 text-[12px] outline-none focus:border-[#0F766E]"
                    />
                    <button
                      type="submit"
                      className="h-8 rounded-[6px] bg-[#0F766E] px-2.5 text-[12px] font-medium text-white hover:bg-[#0B5550]"
                    >
                      Save
                    </button>
                  </form>

                  <div className="mt-3 max-h-48 space-y-1 overflow-y-auto border-t pt-2 ledger-hairline">
                    {savedViews.length === 0 ? (
                      <div className="py-2 text-center text-[12px] text-[#7B7266]">No saved views yet</div>
                    ) : (
                      savedViews.map((v) => (
                        <div
                          key={v.id}
                          className="flex items-center justify-between rounded-[6px] px-2 py-1.5 hover:bg-[#EFE9DF]/70"
                        >
                          <button
                            type="button"
                            onClick={() => {
                              onApplySavedView(v);
                              navigate(v.page || "/");
                              setViewsOpen(false);
                            }}
                            className="truncate text-left text-[12px] font-medium text-[#1F1B16]"
                          >
                            {v.name}
                          </button>
                          <button
                            type="button"
                            onClick={() => onDeleteView(v.id)}
                            aria-label={`Delete ${v.name}`}
                            className="text-[#7B7266] hover:text-[#C2410C]"
                          >
                            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            {/* Universal Ctrl+K Search Trigger */}
            <button
              type="button"
              aria-label="Search" onClick={onOpenCommandPalette}
              className="ui-transition inline-flex h-8 items-center gap-2 rounded-[8px] border border-[rgba(31,27,22,0.14)] bg-[#FDFBF7] px-3 text-[12px] text-[#5E554A] hover:bg-[#EFE9DF] hover:text-[#1F1B16]"
            >
              <Search className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Search</span>
              <kbd className="font-mono-tabular rounded-[4px] border border-[rgba(31,27,22,0.12)] bg-[#F7F4EE] px-1.5 py-0.5 text-[10px] text-[#7B7266]">
                Ctrl K
              </kbd>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-6 py-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
