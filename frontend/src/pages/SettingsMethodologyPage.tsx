import React, { useEffect, useState } from "react";
import { Upload, FileText, Database } from "lucide-react";
import {
  buildDocxUrl,
  fetchDatasets,
  fetchMethodology,
  selectDataset,
  uploadDataset,
} from "../api";
import type { DatasetEntry, MethodologyResponse } from "../types";
import { PcaClusterScatter } from "../components/DataViz";
import { StatCardGrid } from "../components/LedgerUI";

export function SettingsMethodologyPage({
  onDatasetChanged,
}: {
  onDatasetChanged: () => void;
}) {
  const [datasets, setDatasets] = useState<DatasetEntry[]>([]);
  const [activeKey, setActiveKey] = useState("");
  const [methodData, setMethodData] = useState<MethodologyResponse | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  async function refreshAll() {
    const [dsRes, mRes] = await Promise.all([fetchDatasets(), fetchMethodology()]);
    setDatasets(dsRes.datasets);
    setActiveKey(dsRes.activeDataset);
    setMethodData(mRes);
  }

  useEffect(() => {
    refreshAll().catch(() => {});
  }, []);

  async function handleSelectDataset(key: string) {
    await selectDataset(key);
    await refreshAll();
    onDatasetChanged();
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    try {
      await uploadDataset(file);
      await refreshAll();
      onDatasetChanged();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  const val = methodData?.validation ?? {};
  const out = methodData?.outliers ?? {};
  const cl = methodData?.clustering;
  const lr = methodData?.attritionModel;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b pb-4 ledger-hairline">
        <div>
          <h1 className="text-[28px] font-medium tracking-[-0.015em] text-[#1F1B16]">
            Methodology & Data Engine
          </h1>
          <p className="mt-1 text-[14px] text-[#5E554A]">
            Dataset import, schema verification, clustering validation, out-of-fold classification metrics, and Word exports
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={buildDocxUrl("research_paper")}
            className="ui-transition inline-flex h-9 items-center gap-1.5 rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] font-medium text-[#1F1B16] hover:bg-[#EFE9DF]"
          >
            <FileText className="h-3.5 w-3.5" strokeWidth={1.5} />
            Research Paper (.docx)
          </a>
          <a
            href={buildDocxUrl("executive_summary")}
            className="ui-transition inline-flex h-9 items-center gap-1.5 rounded-[8px] bg-[#0F766E] px-3 text-[13px] font-medium text-white hover:bg-[#0B5550]"
          >
            <FileText className="h-3.5 w-3.5" strokeWidth={1.5} />
            Executive Summary (.docx)
          </a>
        </div>
      </div>

      {/* Dataset Picker & Upload Panel */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="ledger-card p-5 space-y-4">
          <div className="flex items-center gap-2 text-[15px] font-medium text-[#1F1B16]">
            <Database className="h-4 w-4 text-[#0F766E]" strokeWidth={1.5} />
            Active workforce dataset
          </div>

          <select
            aria-label="Select dataset"
            value={activeKey}
            onChange={(e) => handleSelectDataset(e.target.value)}
            className="h-9 w-full rounded-[8px] border border-[rgba(31,27,22,0.16)] bg-[#FDFBF7] px-3 text-[13px] text-[#1F1B16] outline-none focus:border-[#0F766E]"
          >
            {datasets.map((d) => (
              <option key={d.key} value={d.key}>
                {d.label} ({d.source})
              </option>
            ))}
          </select>

          <label className="ui-transition flex cursor-pointer items-center justify-center gap-2 rounded-[10px] border border-dashed border-[rgba(31,27,22,0.22)] bg-[#F7F4EE]/70 px-4 py-4 text-[13px] font-medium text-[#5E554A] hover:bg-[#EFE9DF]">
            <Upload className="h-4 w-4" strokeWidth={1.5} />
            {uploading ? "Analyzing uploaded CSV..." : "Upload custom HR CSV file"}
            <input type="file" accept=".csv" onChange={handleFileUpload} className="hidden" />
          </label>

          {uploadError ? (
            <div className="rounded-[8px] border border-[#C2410C]/30 bg-[#FCEEE8] px-3 py-2 text-[12px] text-[#C2410C]">
              {uploadError}
            </div>
          ) : null}
        </div>

        {/* Schema Audit Summary */}
        <div className="ledger-card p-5 space-y-3">
          <div className="text-[15px] font-medium text-[#1F1B16]">Automated schema & outlier audit</div>
          <div className="grid grid-cols-2 gap-3 text-[13px]">
            <div className="rounded-[8px] bg-[#F7F4EE] px-3 py-2">
              <div className="text-[11px] text-[#7B7266]">Rows / columns</div>
              <div className="font-mono-tabular font-medium">
                {String(val.n_rows ?? "—")} × {String(val.n_raw_columns ?? "—")}
              </div>
            </div>
            <div className="rounded-[8px] bg-[#F7F4EE] px-3 py-2">
              <div className="text-[11px] text-[#7B7266]">Missing values / dupes</div>
              <div className="font-mono-tabular font-medium">
                {String(val.missing_values_total ?? 0)} nulls · {String(val.duplicate_rows ?? 0)} dupes
              </div>
            </div>
            <div className="rounded-[8px] bg-[#F7F4EE] px-3 py-2">
              <div className="text-[11px] text-[#7B7266]">Late-career outliers scored</div>
              <div className="font-mono-tabular font-medium">
                {String(out.n_outliers ?? 0)} excluded from fit, scored post-fit
              </div>
            </div>
            <div className="rounded-[8px] bg-[#F7F4EE] px-3 py-2">
              <div className="text-[11px] text-[#7B7266]">Employee ID mode</div>
              <div className="font-mono-tabular font-medium">
                {val.employee_id_created_from_row ? "Row number (1..N)" : "Source CSV column"}
              </div>
            </div>
          </div>
          {methodData ? (
            <ul className="space-y-1 pt-1 text-[12px] text-[#5E554A]">
              {methodData.formulas.caveats.map((c) => (
                <li key={c}>· {c}</li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>

      {/* ML Validation KPIs */}
      {cl && lr ? (
        <StatCardGrid
          cards={[
            {
              label: "K-Means clusters",
              value: `k = ${cl.chosenK}`,
              note: `Inlier silhouette ${cl.silhouetteInliers.toFixed(4)}`,
            },
            {
              label: "Ward hierarchical ARI",
              value: cl.ariVsHierarchical.toFixed(4),
              note: "Agreement between K-Means & Ward clustering",
              tone: "accent",
            },
            {
              label: "OOF Logistic ROC-AUC",
              value: lr.rocAucAll.toFixed(4),
              note: `${lr.nSplitsUsed}-fold filter (${lr.rocAucInliers.toFixed(4)} inliers)`,
            },
            {
              label: "Filter precision / recall",
              value: `${(lr.precisionAll * 100).toFixed(1)}% / ${(lr.recallAll * 100).toFixed(1)}%`,
              note: `TP ${lr.confusionMatrix.tp} · FP ${lr.confusionMatrix.fp} · FN ${lr.confusionMatrix.fn}`,
            },
          ]}
        />
      ) : null}

      {/* PCA Map + K-Evaluation Table */}
      {cl ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="ledger-card p-5 space-y-3">
            <div>
              <h2 className="text-[15px] font-medium text-[#1F1B16]">
                2D Career Space ({cl.pcaExplainedVariance[0]}% + {cl.pcaExplainedVariance[1]}% variance)
              </h2>
              <p className="text-[12px] text-[#7B7266]">
                Protected/target attributes excluded: {cl.excludedColumns.join(", ")}
              </p>
            </div>
            <PcaClusterScatter points={cl.pcaSample} />
            <div className="flex flex-wrap gap-3 pt-1 text-[11px] text-[#5E554A]">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#C2410C]" />
                Early-Tenure Explorers
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#0F766E]" />
                Promotion-Stalled Stagnation
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#A59B8C]" />
                Steady Contributors
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#5E554A]" />
                Long-Tenure Senior Veterans
              </span>
            </div>
          </div>

          <div className="ledger-card overflow-hidden">
            <div className="border-b px-5 py-3.5 ledger-hairline">
              <h2 className="text-[15px] font-medium text-[#1F1B16]">Elbow & Silhouette sweep (k=2..8)</h2>
            </div>
            <table className="w-full border-collapse text-left text-[13px]">
              <thead>
                <tr className="border-b bg-[#F7F4EE]/70 text-[12px] font-medium text-[#5E554A] ledger-hairline">
                  <th className="px-4 py-2">k</th>
                  <th className="px-4 py-2 text-right">Silhouette</th>
                  <th className="px-4 py-2 text-right">Inertia</th>
                  <th className="px-4 py-2 text-right">Ward ARI</th>
                </tr>
              </thead>
              <tbody>
                {cl.kEvaluation.map((row) => (
                  <tr
                    key={row.k}
                    className={`border-b last:border-b-0 ledger-hairline ${
                      row.k === cl.chosenK ? "bg-[#E6F2F0]/60 font-medium" : ""
                    }`}
                  >
                    <td className="font-mono-tabular px-4 py-2">{row.k}</td>
                    <td className="font-mono-tabular px-4 py-2 text-right">{row.silhouette.toFixed(4)}</td>
                    <td className="font-mono-tabular px-4 py-2 text-right">{row.inertia.toFixed(1)}</td>
                    <td className="font-mono-tabular px-4 py-2 text-right">{row.ari_vs_hierarchical.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {/* Documented Scoring Formulas */}
      {methodData ? (
        <div className="ledger-card p-5 space-y-2.5">
          <h2 className="text-[15px] font-medium text-[#1F1B16]">Documented scoring formulas</h2>
          <div className="space-y-2 text-[12px] text-[#5E554A]">
            <div>
              <span className="font-medium text-[#1F1B16]">Promotion Gap Score:</span>{" "}
              <code className="font-mono-tabular rounded bg-[#F7F4EE] px-1.5 py-0.5 text-[#1F1B16]">
                {methodData.formulas.promotionGapScore}
              </code>
            </div>
            <div>
              <span className="font-medium text-[#1F1B16]">Retention Opportunity Index:</span>{" "}
              <code className="font-mono-tabular rounded bg-[#F7F4EE] px-1.5 py-0.5 text-[#1F1B16]">
                {methodData.formulas.retentionOpportunityIndex}
              </code>
            </div>
            <div>
              <span className="font-medium text-[#1F1B16]">Stagnation Signal:</span>{" "}
              <code className="font-mono-tabular rounded bg-[#F7F4EE] px-1.5 py-0.5 text-[#1F1B16]">
                {methodData.formulas.stagnationSignal}
              </code>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
