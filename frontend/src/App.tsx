import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes, useNavigate } from "react-router-dom";
import {
  createSavedView,
  deleteSavedView,
  fetchWorkspace,
} from "./api";
import type { FilterState, RoleScope, SavedView, WorkspaceResponse } from "./types";
import { AppShell } from "./components/AppShell";
import { CommandPalette } from "./components/CommandPalette";
import { EmployeeDossierDrawer } from "./components/EmployeeDossierDrawer";
import { OverviewPage } from "./pages/OverviewPage";
import { CareerPathsPage } from "./pages/CareerPathsPage";
import { PromotionGapsPage } from "./pages/PromotionGapsPage";
import { RetentionPage } from "./pages/RetentionPage";
import { TeamsPage } from "./pages/TeamsPage";
import { SettingsMethodologyPage } from "./pages/SettingsMethodologyPage";

const DEFAULT_FILTERS: FilterState = {
  department: "All",
  jobRole: "All",
  careerStage: "All",
  gapThreshold: 65,
  riskCutoff: 0.35,
  roleScope: "hr_leadership",
  departmentLead: "",
};

function AppWorkspace() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [workspace, setWorkspace] = useState<WorkspaceResponse | null>(null);
  const [wsError, setWsError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [activeEmployeeId, setActiveEmployeeId] = useState<string | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const triggerRefresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    let active = true;
    setWsError(null);
    fetchWorkspace(filters)
      .then((res) => {
        if (active) setWorkspace(res);
      })
      .catch((err) => {
        if (active) setWsError(err instanceof Error ? err.message : "Failed to load workforce data");
      });
    return () => {
      active = false;
    };
  }, [filters, refreshKey]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function updateFilters(next: Partial<FilterState>) {
    setFilters((cur) => ({ ...cur, ...next }));
  }

  function resetFilters() {
    setFilters((cur) => ({
      ...DEFAULT_FILTERS,
      roleScope: cur.roleScope,
      departmentLead: cur.departmentLead,
    }));
  }

  async function handleSaveView(name: string, page: string) {
    await createSavedView({
      name,
      page,
      filters,
      role_scope: filters.roleScope,
    });
    triggerRefresh();
  }

  async function handleDeleteView(id: number) {
    await deleteSavedView(id);
    triggerRefresh();
  }

  function handleApplySavedView(view: SavedView) {
    setFilters((cur) => ({
      ...cur,
      ...view.filters,
      roleScope: (view.role_scope as RoleScope) || cur.roleScope,
    }));
  }

  return (
    <AppShell
      activeDataset={workspace?.activeDataset || "Palo Alto Networks"}
      filteredCount={workspace?.filteredCount ?? 0}
      totalEmployees={workspace?.totalEmployees ?? 0}
      departments={workspace?.filterOptions.departments ?? []}
      filters={filters}
      savedViews={workspace?.savedViews ?? []}
      onChangeFilters={updateFilters}
      onOpenCommandPalette={() => setPaletteOpen(true)}
      onSaveView={handleSaveView}
      onDeleteView={handleDeleteView}
      onApplySavedView={handleApplySavedView}
    >
      {wsError ? (
        <div className="ledger-card border-[#C2410C]/30 bg-[#FCEEE8] px-5 py-4 text-[13px] text-[#C2410C]">
          Could not connect to PROGTRACK API: {wsError}
        </div>
      ) : !workspace ? (
        <div className="py-12 text-[14px] text-[#7B7266]">Loading workforce workspace...</div>
      ) : (
        <Routes>
          <Route
            path="/"
            element={
              <OverviewPage
                workspace={workspace}
                filters={filters}
                refreshKey={refreshKey}
                onChangeFilters={updateFilters}
                onResetFilters={resetFilters}
                onSelectEmployee={setActiveEmployeeId}
              />
            }
          />
          <Route
            path="/career-paths"
            element={
              <CareerPathsPage
                workspace={workspace}
                filters={filters}
                refreshKey={refreshKey}
                onChangeFilters={updateFilters}
                onResetFilters={resetFilters}
                onSelectEmployee={setActiveEmployeeId}
              />
            }
          />
          <Route
            path="/promotion-gaps"
            element={
              <PromotionGapsPage
                workspace={workspace}
                filters={filters}
                refreshKey={refreshKey}
                onChangeFilters={updateFilters}
                onResetFilters={resetFilters}
                onSelectEmployee={setActiveEmployeeId}
              />
            }
          />
          <Route
            path="/retention"
            element={
              <RetentionPage
                workspace={workspace}
                filters={filters}
                refreshKey={refreshKey}
                onChangeFilters={updateFilters}
                onResetFilters={resetFilters}
                onSelectEmployee={setActiveEmployeeId}
              />
            }
          />
          <Route
            path="/teams"
            element={
              <TeamsPage
                workspace={workspace}
                filters={filters}
                refreshKey={refreshKey}
                onChangeFilters={updateFilters}
                onResetFilters={resetFilters}
                onSelectEmployee={setActiveEmployeeId}
              />
            }
          />
          <Route
            path="/settings"
            element={
              <SettingsMethodologyPage
                onDatasetChanged={() => {
                  setFilters(DEFAULT_FILTERS);
                  triggerRefresh();
                }}
              />
            }
          />
        </Routes>
      )}

      <EmployeeDossierDrawer
        employeeId={activeEmployeeId}
        filters={filters}
        onClose={() => setActiveEmployeeId(null)}
        onSaved={triggerRefresh}
      />

      <CommandPalette
        open={paletteOpen}
        filters={filters}
        onClose={() => setPaletteOpen(false)}
        onSelectEmployee={setActiveEmployeeId}
        onQuickFilter={(next, navTo) => {
          updateFilters(next);
          if (navTo) navigate(navTo);
        }}
      />
    </AppShell>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppWorkspace />
    </BrowserRouter>
  );
}
