// Owner: Monika (M7) — typed call for the Compare page (ARCHITECTURE §6.11). All traffic goes through client.ts.
import { useQuery } from "@tanstack/react-query";
import { post } from "./client";
import type { CompareRequest, CompareResponse } from "./types";

export const compareDocuments = (body: CompareRequest) => post<CompareResponse>("/compare", body);

/**
 * POST /compare for the pair in the URL. A query (not a mutation) so ?a=&b=&topic= deep links run on load,
 * and the result is cached: every call is written to the audit log, so the same pair is never re-sent.
 */
export function useCompare(req: CompareRequest | null) {
  return useQuery({
    queryKey: ["compare", req?.doc_a_id, req?.doc_b_id, req?.topic ?? ""],
    queryFn: () => compareDocuments(req as CompareRequest),
    enabled: req !== null,
    staleTime: Infinity,
    retry: false,
  });
}
