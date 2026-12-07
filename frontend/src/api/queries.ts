// Owner: Monika (M8) — typed calls for the Audit page (ARCHITECTURE §6.12, §6.13). All traffic goes through client.ts.
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { get, qs, USE_MOCKS } from "./client";
import type { AnswerStatus, AskResponse, QueryDetail, QueryListResponse, Rating } from "./types";

export const AUDIT_PAGE_SIZE = 20; // fixed by the backend (§6.12)

export interface QueryFilters {
  status?: AnswerStatus;
  rating?: Rating;
  page: number;
}

export const listQueries = (f: QueryFilters) =>
  get<QueryListResponse>(`/queries${qs({ status: f.status, rating: f.rating, page: f.page })}`).then((res) =>
    USE_MOCKS ? filterMockList(res, f) : res,
  );

export const getQuery = (id: number) => get<QueryDetail>(`/queries/${id}`).then((res) => pickMockDetail(id, res));

/** GET /queries. Keeps the previous page on screen while the next one loads. */
export function useQueryList(filters: QueryFilters) {
  return useQuery({
    queryKey: ["queries", filters],
    queryFn: () => listQueries(filters),
    placeholderData: keepPreviousData,
  });
}

/** GET /queries/{id}. Only runs when a row is selected. */
export function useQueryDetail(id: number | null) {
  return useQuery({
    queryKey: ["queries", "detail", id],
    queryFn: () => getQuery(id as number),
    enabled: id !== null,
  });
}

// ---------- Mock mode only ----------
// client.ts serves one file per route and ignores the query string. These helpers make the mock
// list respect the filters and the drawer show the clicked row. Never run against the real API.
let lastMockList: QueryListResponse | null = null;

function filterMockList(res: QueryListResponse, f: QueryFilters): QueryListResponse {
  lastMockList = res;
  const items = res.items.filter((q) => (!f.status || q.status === f.status) && (!f.rating || q.rating === f.rating));
  return { items, total: items.length };
}

const askMocks = import.meta.glob("../mocks/monika/ask_*.json", { import: "default" });
const MOCK_VARIANTS: [RegExp, string][] = [
  [/incident|escalation/i, "ask_restricted"],
  [/meal|per diem/i, "ask_conflict"],
  [/exception/i, "ask_abstained"],
  [/^what'?s the limit\??$/i, "ask_ambiguous"],
];

async function pickMockDetail(id: number, res: QueryDetail): Promise<QueryDetail> {
  if (!USE_MOCKS) return res;
  const row = lastMockList?.items.find((q) => q.query_id === id);
  if (!row || row.query_id === res.query_id) return res;
  const name = MOCK_VARIANTS.find(([re]) => re.test(row.question))?.[1];
  const load = name ? askMocks[`../mocks/monika/${name}.json`] : undefined;
  const base: AskResponse = load ? ((await load()) as AskResponse) : res;
  return {
    ...base,
    query_id: row.query_id,
    question: row.question,
    user: row.user,
    created_at: row.created_at,
    status: row.status,
    answer_mode: row.answer_mode,
    confidence: row.confidence,
    kind: "ask",
    model: row.answer_mode === "llm" ? res.model : null,
    feedback: row.rating
      ? [{ feedback_id: row.query_id * 10, user: row.user, rating: row.rating, issue: row.rating === "down" ? "missing_citation" : null, comment: row.rating === "down" ? "Should cite both policies side by side." : null, created_at: row.created_at }]
      : [],
  };
}
