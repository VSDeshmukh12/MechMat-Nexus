import { useChartColors } from "../hooks/useTheme";
/** Colour follows the family (entity), by its index in the API's family list, never by rank. Shapes add a non-colour cue. */
export const SHAPES = ["circle", "square", "triangle", "diamond", "cross"] as const;
export function useFamilyStyle(families: string[]) {
  const c = useChartColors();
  return (f: string) => { const i = Math.max(0, families.indexOf(f)); return { color: c.series[i % c.series.length], shape: SHAPES[i % SHAPES.length] }; };
}
