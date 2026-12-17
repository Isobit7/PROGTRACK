import type {
  DatasetEntry,
  EmployeeDossier,
  EmployeesResponse,
  FilterState,
  MethodologyResponse,
  SavedView,
  WorkflowStatus,
  WorkspaceResponse,
} from "./types";

function buildFilterParams(filters: FilterState, extra: Record<string, string | number | boolean | undefined> = {}): string {
  const qs = new URLSearchParams();
  if (filters.department !== "All") qs.set("department", filters.department);
  if (filters.jobRole !== "All") qs.set("job_role", filters.jobRole);
  if (filters.careerStage !== "All") qs.set("career_stage", filters.careerStage);
  qs.set("role_scope", filters.roleScope);
  if (filters.roleScope === "department_lead" && filters.departmentLead) {
    qs.set("department_lead", filters.departmentLead);
  }
  qs.set("gap_threshold", String(filters.gapThreshold));
  qs.set("risk_cutoff", String(filters.riskCutoff));

  Object.entries(extra).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "" && v !== "All") {
      qs.set(k, String(v));
    }
  });
  return qs.toString();
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return (await res.json()) as T;
}

export async function fetchWorkspace(filters: FilterState): Promise<WorkspaceResponse> {
  const q = buildFilterParams(filters);
  const res = await fetch(`/api/workspace?${q}`);
  return handleJson<WorkspaceResponse>(res);
}

export async function fetchEmployees(
  filters: FilterState,
  options: {
    search?: string;
    cluster?: string;
    action?: string;
    gapLevel?: string;
    retentionOnly?: boolean;
    activeOnly?: boolean;
    team?: string;
    workflowStatus?: string;
    sortBy?: string;
    sortDir?: "asc" | "desc";
    limit?: number;
    offset?: number;
  } = {},
): Promise<EmployeesResponse> {
  const q = buildFilterParams(filters, {
    search: options.search,
    cluster: options.cluster,
    action: options.action,
    gap_level: options.gapLevel,
    retention_only: options.retentionOnly ? "true" : undefined,
    active_only: options.activeOnly ? "true" : undefined,
    team: options.team,
    workflow_status: options.workflowStatus,
    sort_by: options.sortBy,
    sort_dir: options.sortDir,
    limit: options.limit ?? 80,
    offset: options.offset ?? 0,
  });
  const res = await fetch(`/api/employees?${q}`);
  return handleJson<EmployeesResponse>(res);
}

export async function fetchDossier(
  employeeId: string,
  filters: Pick<FilterState, "gapThreshold" | "riskCutoff">,
): Promise<EmployeeDossier> {
  const qs = new URLSearchParams({
    gap_threshold: String(filters.gapThreshold),
    risk_cutoff: String(filters.riskCutoff),
  });
  const res = await fetch(`/api/employees/${encodeURIComponent(employeeId)}?${qs.toString()}`);
  return handleJson<EmployeeDossier>(res);
}

export async function updateEmployeeAction(
  employeeId: string,
  payload: { status: WorkflowStatus; owner: string; notes: string },
): Promise<void> {
  const res = await fetch(`/api/employees/${encodeURIComponent(employeeId)}/action`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  await handleJson(res);
}

export async function createSavedView(payload: {
  name: string;
  page: string;
  filters: Partial<FilterState>;
  role_scope: string;
}): Promise<SavedView> {
  const res = await fetch("/api/saved-views", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJson<SavedView>(res);
}

export async function deleteSavedView(viewId: number): Promise<void> {
  const res = await fetch(`/api/saved-views/${viewId}`, { method: "DELETE" });
  await handleJson(res);
}

export async function fetchMethodology(): Promise<MethodologyResponse> {
  const res = await fetch("/api/methodology");
  return handleJson<MethodologyResponse>(res);
}

export async function fetchDatasets(): Promise<{ activeDataset: string; datasets: DatasetEntry[] }> {
  const res = await fetch("/api/datasets");
  return handleJson(res);
}

export async function selectDataset(dataset: string): Promise<void> {
  const res = await fetch(`/api/datasets/select?dataset=${encodeURIComponent(dataset)}`, { method: "POST" });
  await handleJson(res);
}

export async function uploadDataset(file: File): Promise<{ activeDataset: string; validation: Record<string, unknown> }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/datasets/upload", { method: "POST", body: form });
  return handleJson(res);
}

export function buildExportUrl(kind: "retention" | "workforce", filters: FilterState): string {
  const q = buildFilterParams(filters);
  return `/api/export/${kind}.csv?${q}`;
}

export function buildDocxUrl(kind: "research_paper" | "executive_summary"): string {
  return `/api/export/report/${kind}`;
}
