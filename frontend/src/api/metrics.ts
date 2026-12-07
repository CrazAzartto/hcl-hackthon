// Owner: Monika (M9) — typed call for the Metrics page (ARCHITECTURE §6.15). All traffic goes through client.ts.
import { useQuery } from "@tanstack/react-query";
import { get } from "./client";
import type { Metrics } from "./types";

export const getMetrics = () => get<Metrics>("/metrics");

export function useMetrics() {
  return useQuery({ queryKey: ["metrics"], queryFn: getMetrics, staleTime: 30_000 });
}
