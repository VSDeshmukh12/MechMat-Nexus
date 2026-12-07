import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { HealthProvider } from "./HealthContext";
import { CompareProvider } from "./CompareContext";
import { StatusBanner } from "../components/layout/StatusBanner";

const health = (over: object) => ({ status: "ok", api_version: "0.4.0", uptime_seconds: 1, dataset: { loaded: true }, models: {}, model_metrics: { loaded: true }, sklearn_runtime_version: "1.8.0", warnings: [], ...over });
const show = () => render(<MemoryRouter><HealthProvider><CompareProvider><StatusBanner /></CompareProvider></HealthProvider></MemoryRouter>);
afterEach(() => vi.unstubAllGlobals());

describe("StatusBanner", () => {
  it("shows the API's sklearn warning verbatim when degraded", async () => {
    const w = "scikit-learn 1.8.0 differs from training version 1.9.1";
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(health({ status: "degraded", warnings: [w] })), { status: 200 })));
    show(); await waitFor(() => expect(screen.getByTestId("status-banner")).toHaveAttribute("data-state", "degraded")); expect(screen.getByText(w)).toBeInTheDocument();
  });
  it("shows an unavailable banner for a 503 body", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(health({ status: "unavailable", dataset: { loaded: false }, warnings: ["dataset missing"] })), { status: 503 })));
    show(); await waitFor(() => expect(screen.getByTestId("status-banner")).toHaveAttribute("data-state", "unavailable")); expect(screen.getByText("dataset missing")).toBeInTheDocument();
  });
  it("shows an offline banner when the API cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("x"); }));
    show(); await waitFor(() => expect(screen.getByTestId("status-banner")).toHaveAttribute("data-state", "offline"));
  });
  it("renders nothing when healthy", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(health({})), { status: 200 })));
    show(); await new Promise((r) => setTimeout(r, 50)); expect(screen.queryByTestId("status-banner")).toBeNull();
  });
});
