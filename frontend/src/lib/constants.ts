import type { PropertyCode } from "../api/types";
/** Fixed vocabulary of property codes (labels/units/directions are always taken from the API at run time). */
export const PROPERTY_CODES: PropertyCode[] = ["Su", "Sy", "Ro", "E", "A5", "Bhn", "HV", "Su_per_Ro", "Sy_per_Ro"];
export const TABLE_PROPS: PropertyCode[] = ["Su", "Sy", "Ro", "A5", "Bhn", "HV"];
export const NAV = [
  { to: "/", label: "Dashboard", icon: "grid" }, { to: "/explorer", label: "Material Explorer", icon: "search" },
  { to: "/predict", label: "Prediction Studio", icon: "spark" }, { to: "/recommend", label: "Recommendation", icon: "target" },
  { to: "/compare", label: "Comparison", icon: "columns" }, { to: "/explain", label: "Explainable AI", icon: "bulb" }, { to: "/about", label: "About", icon: "info" },
] as const;
export const COMPARE_MAX = 6;
