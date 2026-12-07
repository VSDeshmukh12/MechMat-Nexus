import { request } from "./client";
import type { CompareResponse, Health, MaterialDetail, MaterialPage, PerformanceResponse, PredictRequest, PredictResponse, PropertiesResponse, PropertyCode, RecommendRequest, RecommendResponse } from "./types";

export interface MaterialQuery { q?: string; family?: string; standard?: string; has?: string[]; page?: number; page_size?: number; sort_by?: string; order?: "asc" | "desc" }

// The health endpoint answers 503 with a valid body when the dataset is unavailable; that body is what the UI needs.
export const getHealth = (signal?: AbortSignal) => request<Health>("/api/health", { signal, acceptStatuses: [503], timeoutMs: 8000 });
export const getMaterials = (q: MaterialQuery, signal?: AbortSignal) => request<MaterialPage>("/api/materials", { query: { ...q }, signal });
export const getMaterial = (id: string, signal?: AbortSignal) => request<MaterialDetail>(`/api/materials/${encodeURIComponent(id)}`, { signal });
export const getProperties = (signal?: AbortSignal) => request<PropertiesResponse>("/api/properties", { signal });
export const postPredict = (body: PredictRequest, signal?: AbortSignal) => request<PredictResponse>("/api/predict", { method: "POST", body, signal });
export const postRecommend = (body: RecommendRequest, signal?: AbortSignal) => request<RecommendResponse>("/api/recommend", { method: "POST", body, signal, timeoutMs: 60000 });
export const postCompare = (ids: string[], properties?: PropertyCode[], signal?: AbortSignal) => request<CompareResponse>("/api/compare", { method: "POST", body: { ids, ...(properties ? { properties } : {}) }, signal });
export const getPerformance = (opts: { task?: string; include_all_models?: boolean } = {}, signal?: AbortSignal) => request<PerformanceResponse>("/api/model-performance", { query: opts, signal });

/** All materials (≈1,300) by paging at the API's 200-row maximum; cached because several pages use it. */
export const getAllMaterials = (signal?: AbortSignal) => cachedAll(signal);
import { cached } from "./cache";
import type { MaterialSummary } from "./types";
function cachedAll(signal?: AbortSignal): Promise<MaterialSummary[]> {
  return cached("all-materials", async () => {
    const first = await getMaterials({ page_size: 200, page: 1 }, signal);
    const rest = await Promise.all(Array.from({ length: first.total_pages - 1 }, (_, i) => getMaterials({ page_size: 200, page: i + 2 }, signal)));
    return [first, ...rest].flatMap((p) => p.items);
  });
}
