export type WorkflowStatus = "Needs Review" | "Scheduled" | "In Progress" | "Completed";

export type RoleScope = "hr_leadership" | "department_lead";

export interface FilterState {
  department: string;
  jobRole: string;
  careerStage: string;
  gapThreshold: number;
  riskCutoff: number;
  roleScope: RoleScope;
  departmentLead: string;
}

export interface SavedView {
  id: number;
  name: string;
  page: string;
  filters: Partial<FilterState>;
  role_scope: string;
  created_at: string;
}

export interface WorkspaceKPIs {
  totalInScope: number;
  activeCount: number;
  departedCount: number;
  turnoverRatePct: number;
  avgPromotionWaitPct: number;
  avgRoleStagnationPct: number;
  avgGapScore: number;
  highGapCount: number;
  mediumGapCount: number;
  highTrainingNeedCount: number;
  highTrainingNeedPct: number;
  eligibleRetentionCount: number;
  eligibleShareActivePct: number;
  avgOpportunityScore: number;
  immediatePromotionsCount: number;
  healthyContinuityCount: number;
  earlyOnboardingRiskCount: number;
  extendedSameManagerCount: number;
}

export interface CareerSegment {
  name: string;
  description: string;
  employees: number;
  sharePct: number;
  turnoverRatePct: number;
  avgTenure: number;
  avgYearsSincePromo: number;
  avgPromotionWaitPct: number;
  avgRoleStagnationPct: number;
  avgTrainings: number;
  avgManagerContinuityPct: number;
}

export interface TenuredMetric {
  label: string;
  stayedPct: number;
  leftPct: number;
}

export interface RoleBacklogItem {
  department: string;
  jobRole: string;
  label: string;
  employees: number;
  highGapCount: number;
  avgGapScore: number;
  roleStagnationPct: number;
  avgYearsSincePromo: number;
  turnoverRatePct: number;
}

export interface ActionBreakdownItem {
  action: string;
  count: number;
  sharePct: number;
  note: string;
}

export interface RetentionFunnelItem {
  key: string;
  label: string;
  note: string;
  count: number;
  sharePct: number;
  tone: "priority" | "neutral" | "alert" | "muted";
}

export interface RetentionDriverItem {
  label: string;
  impact: number;
  direction: "increases_risk" | "supports_retention";
}

export interface ManagerTenureBand {
  band: string;
  employees: number;
  turnoverRatePct: number;
  avgPromotionWaitPct: number;
  avgYearsSincePromo: number;
  avgJobLevel: number;
}

export interface ManagerSignalItem {
  name: string;
  note: string;
  count: number;
  sharePct: number;
  turnoverRatePct: number;
  tone: string;
}

export interface TeamSummaryItem {
  team: string;
  department: string;
  jobRole: string;
  headcount: number;
  departed: number;
  turnoverRatePct: number;
  avgTenure: number;
  avgYearsSincePromo: number;
  promotionWaitPct: number;
  roleStagnationPct: number;
  managerContinuityPct: number;
}

export interface WorkspaceResponse {
  activeDataset: string;
  totalEmployees: number;
  filteredCount: number;
  filterOptions: {
    departments: string[];
    jobRoles: string[];
    careerStages: string[];
  };
  savedViews: SavedView[];
  kpis: WorkspaceKPIs | null;
  segments: CareerSegment[];
  tenuredComparison: {
    tenuredCount: number;
    departedTenuredCount: number;
    metrics: TenuredMetric[];
  };
  roleBacklog: RoleBacklogItem[];
  actionBreakdown: ActionBreakdownItem[];
  retentionFunnel: RetentionFunnelItem[];
  retentionDrivers: RetentionDriverItem[];
  managerTenureBands: ManagerTenureBand[];
  managerSignals: ManagerSignalItem[];
  teams: TeamSummaryItem[];
  teamDefinition: string;
  managerCorrelations?: {
    stabilityVsTurnover: number;
    stabilityVsRoleStagnation: number;
  };
  workflowProgress: Record<WorkflowStatus, number>;
}

export interface EmployeeItem {
  employeeId: string;
  department: string;
  jobRole: string;
  careerStage: string;
  team: string;
  clusterName: string;
  attrition: number;
  yearsAtCompany: number;
  yearsInCurrentRole: number;
  yearsSinceLastPromotion: number;
  yearsWithCurrManager: number;
  trainingTimesLastYear: number;
  promotionGapScore: number;
  promotionGapLevel: "Low" | "Medium" | "High";
  promotionGapRatio: number;
  roleStagnationPct: number;
  managerContinuityPct: number;
  trainingNeedLevel: string;
  trainingNeedScore: number;
  managerSignal: string;
  engagementAvg: number;
  flightRiskPct: number;
  retentionEligible: boolean;
  retentionStatus: string;
  opportunityScore: number;
  suggestedAction: string;
  actionRationale: string;
  workflowStatus: WorkflowStatus;
  workflowOwner: string;
  workflowNotes: string;
  workflowUpdatedAt: string;
}

export interface EmployeeDossier extends EmployeeItem {
  jobLevel?: number;
  jobSatisfaction?: number;
  jobInvolvement?: number;
  environmentSatisfaction?: number;
  workLifeBalance?: number;
  relationshipSatisfaction?: number;
  performanceRating?: number;
  percentSalaryHike?: number;
  overTime?: string;
  totalWorkingYears?: number;
  businessTravel?: string;
}

export interface EmployeesResponse {
  total: number;
  limit: number;
  offset: number;
  items: EmployeeItem[];
}

export interface DatasetEntry {
  key: string;
  label: string;
  source: "workspace" | "uploaded";
  filename: string;
  active: boolean;
}

export interface MethodologyResponse {
  dataset: string;
  validation: Record<string, unknown>;
  outliers: Record<string, unknown>;
  clustering: {
    chosenK: number;
    silhouetteInliers: number;
    ariVsHierarchical: number;
    pcaExplainedVariance: number[];
    excludedColumns: string[];
    clusteringFeatures: string[];
    kEvaluation: Array<{ k: number; inertia: number; silhouette: number; ari_vs_hierarchical: number }>;
    clusterProfiles: Array<Record<string, unknown>>;
    pcaSample: Array<{
      EmployeeID: number | string;
      PC1: number;
      PC2: number;
      ClusterName: string;
      Department: string;
      JobRole: string;
    }>;
  };
  attritionModel: {
    rocAucAll: number;
    rocAucInliers: number;
    precisionAll: number;
    recallAll: number;
    nSplitsUsed: number;
    confusionMatrix: { tn: number; fp: number; fn: number; tp: number };
    featuresUsedCount: number;
  };
  formulas: {
    promotionGapScore: string;
    retentionOpportunityIndex: string;
    stagnationSignal: string;
    caveats: string[];
  };
}
