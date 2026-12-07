// Types mirror the FastAPI response schemas (see docs/API_DOCUMENTATION.md). Nothing here contains data.
export type PropertyCode = "Su" | "Sy" | "Ro" | "E" | "A5" | "Bhn" | "HV" | "Su_per_Ro" | "Sy_per_Ro";
export type PropertyValues = Record<PropertyCode, number | null>;
export type HealthStatus = "ok" | "degraded" | "unavailable";
export interface Component { loaded: boolean; detail?: string | null }
export interface Health {
  status: HealthStatus; api_version: string; uptime_seconds: number; dataset: Component; models: Record<string, Component>;
  model_metrics: Component; sklearn_runtime_version: string; warnings: string[];
}
export interface MaterialSummary {
  id: string; name: string; family: string; standards: string[]; n_dataset_records: number;
  properties: PropertyValues; available_properties: string[]; data_flags: string[];
}
export interface MaterialPage {
  items: MaterialSummary[]; page: number; page_size: number; total: number; total_pages: number;
  filters_applied: Record<string, unknown>; property_units: Record<string, string>;
}
export interface SourceRecord {
  record_id: string; standard: string; listing_name: string; heat_treatment_text?: string | null; heat_treatment_class: string; description?: string | null;
  sy_is_specification_limit: boolean; sy_greater_than_su_in_source: boolean; shear_modulus_mpa?: number | null; shear_modulus_quality: string;
}
export interface MaterialDetail {
  id: string; name: string; also_listed_as: string[]; standards: string[]; family: string; heat_treatment_classes: string[]; n_dataset_records: number;
  properties: PropertyValues; property_info: Record<string, { label: string; unit: string; derived: boolean; available: boolean }>;
  missing_properties: string[]; source_records: SourceRecord[]; data_quality_notes: string[]; disclosures: string[];
}
export interface PropertyInfo {
  code: PropertyCode; label: string; unit: string; direction: "benefit" | "cost"; derived: boolean; alternatives_with_value: number; share_of_alternatives: number;
  can_be_constraint: boolean; can_be_ranking_criterion: boolean; prediction_targets: string[];
}
export interface NumericInput { unit: string; training_min: number; training_max: number; required: boolean; default_if_omitted?: string | null }
export interface PredictionTaskInfo {
  task: string; target: string; target_unit: string; kind: string; result_label: string; model: string; training_rows: number;
  numeric_inputs: Record<string, NumericInput>; categorical_inputs: { Family: string[]; HT_class: string[] }; target_is_never_an_input: boolean; high_dependence_inputs: string[];
}
export interface PropertiesResponse {
  properties: PropertyInfo[]; prediction_tasks: PredictionTaskInfo[]; families: string[]; heat_treatment_classes: string[]; standards: string[];
  excluded_fields: Record<string, string>; disclosures: string[];
}
export interface PredictRequest { task: string; inputs: Record<string, number>; family: string; heat_treatment_class: string; allow_family_defaults?: boolean }
export interface MetricBlock { R2_mean?: number; R2_sd?: number; MAE_mean?: number; MAE_sd?: number; RMSE_mean?: number; RMSE_sd?: number; R2?: number; MAE?: number; RMSE?: number; n_test?: number }
export interface LofoEntry { r2: number | null; mae: number | null; rmse: number | null; n_test: number; interpretation: string }
export interface PredictResponse {
  task: string; target: string; unit: string; predicted_value: number; result_label: string; is_experimental_measurement: false; data_origin: string;
  model_name: string; model_kind: string; typical_error: { holdout_mae: number | null; cv_grouped_mae: number | null; unit: string; note: string };
  model_metrics: { cv_grouped: MetricBlock | null; holdout: MetricBlock | null; baseline_mean_cv_r2: number | null; n_train_rows: number };
  inputs_used: { numeric: Record<string, number>; family: string; heat_treatment_class: string };
  defaulted_inputs: Record<string, { value: number; unit: string; source: string }>; input_requirements: PredictionTaskInfo;
  warnings: string[];
  family_generalisation: { families_in_training: string[]; requested_family_training_records: number | null; leave_one_family_out_for_requested_family: LofoEntry | null; note: string };
  prediction_interval: null;
}
export interface Constraint { property: PropertyCode; min?: number | null; max?: number | null }
export interface Criterion { property: PropertyCode; weight: number; direction?: "benefit" | "cost" | null }
export interface RecommendRequest {
  criteria: Criterion[]; constraints: Constraint[]; families?: string[] | null; top_n?: number | null; sensitivity?: boolean;
  sensitivity_samples?: number; sensitivity_seed?: number; include_excluded?: boolean;
}
export interface ConstraintCheck { property: string; requirement: string; actual: number; satisfied: boolean; margin_pct: number | null }
export interface CriterionScore { property: string; value: number; unit: string; weight: number; position_0_to_1: number | null; best_in_set: number; worst_in_set: number }
export interface RankedItem {
  rank: number; alt_id: string; name: string; also_listed_as: string[]; standards: string[]; family: string; heat_treatment_classes: string[]; n_dataset_records: number;
  topsis_score: number | null; distance_to_ideal: number; distance_to_worst: number; properties: PropertyValues; constraints_satisfied: ConstraintCheck[];
  criterion_scores: CriterionScore[]; notes: string[]; explanation: string; data_source: string;
}
export interface RecCriterionOut {
  property: string; label: string; unit: string; derived: boolean; type: string; direction: "benefit" | "cost"; direction_overridden: boolean;
  weight_input: number; weight_normalized: number; candidates_with_value: number; missing_among_candidates: number;
}
export interface Sensitivity {
  available: boolean; reason?: string; summary?: string; tracked?: string[];
  method?: { description: string; n_samples: number; seed: number; concentration: number; sweep_grid: number[] };
  one_at_a_time?: Record<string, { weights: number[]; rank_of_tracked: Record<string, number[]>; leader_at_weight: string[][]; base_weight: number; base_leader_first_at_weights: number[] }>;
  monte_carlo?: { stability: { name: string; base_rank: number; share_rank1: number; share_top3: number; rank_min: number; rank_p05: number; rank_median: number; rank_p95: number; rank_max: number }[]; note: string };
}
export interface RecommendResponse {
  request: Record<string, unknown>; funnel: Record<string, number>; criteria: RecCriterionOut[]; ranking: RankedItem[]; total_ranked: number;
  not_rankable: { alt_id: string; name: string; missing_criteria: string[] }[]; not_rankable_truncated: boolean;
  excluded?: { alt_id: string; name: string; reasons: string[]; category: string }[]; excluded_truncated?: boolean;
  disclosures: string[]; method: string; messages: string[]; sensitivity: Sensitivity;
}
export interface CompareResponse {
  materials: { id: string; name: string; family: string; standards: string[]; n_dataset_records: number; data_flags: string[] }[];
  table: { property: PropertyCode; label: string; unit: string; direction: "benefit" | "cost"; derived: boolean; values: Record<string, number | null>; share_of_max: Record<string, number | null>; n_with_value: number; comparable: boolean; best_ids: string[]; spread: number | null }[];
  notes: string[]; disclosures: string[];
}
export interface PerfModelRow { model: string; cv_grouped: MetricBlock; n_train_rows: number; holdout: MetricBlock }
export interface PerfTask {
  task: string; target: string; unit: string; kind: string; result_label: string; best_model: string; selection_rule: string; best: PerfModelRow; baseline: PerfModelRow; n_rows_used: number;
  leave_one_family_out: { held_out_family: string; n_test: number; R2: number; MAE: number; RMSE: number }[]; shuffled_target_check_r2: number;
  permutation_importance: { feature: string; rmse_increase_mean: number; rmse_increase_sd: number }[]; input_requirements: PredictionTaskInfo; high_dependence_inputs: string[]; limitations: string[];
  all_models?: PerfModelRow[]; leave_one_family_out_all_models?: { model: string; held_out_family: string; n_test: number; R2: number; MAE: number; RMSE: number }[];
}
export interface PerformanceResponse { tasks: PerfTask[]; method: Record<string, unknown>; limitations: string[]; source_files: string[] }
