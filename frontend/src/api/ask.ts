// Typed calls for the Ask page (ARCHITECTURE §6.6, §6.10, §6.14). All network traffic goes through client.ts.
import { useMutation, useQuery } from "@tanstack/react-query";
import { get, post, USE_MOCKS } from "./client";
import type {
  AskRequest,
  AskResponse,
  ChunkListResponse,
  FeedbackRequest,
  FeedbackResponse,
} from "./types";

export const askQuestion = (body: AskRequest) => post<AskResponse>("/ask", body).then((res) => pickMockVariant(body, res));

export const sendFeedback = (queryId: number, body: FeedbackRequest) =>
  post<FeedbackResponse>(`/queries/${queryId}/feedback`, body);

export const getDocumentChunks = (docId: number) => get<ChunkListResponse>(`/documents/${docId}/chunks`);

/** POST /ask. Each call is independent, so the page keeps its own per-question history. */
export function useAsk() {
  return useMutation({ mutationFn: askQuestion });
}

export function useFeedback(queryId: number) {
  return useMutation({ mutationFn: (body: FeedbackRequest) => sendFeedback(queryId, body) });
}

/** Full chunk text for the source drawer. Only runs when a document id is known. */
export function useDocumentChunks(docId: number | undefined) {
  return useQuery({
    queryKey: ["documents", docId, "chunks"],
    queryFn: () => getDocumentChunks(docId as number),
    enabled: docId !== undefined,
  });
}

// ---------- Mock mode only ----------
// client.ts maps POST /ask to one file (an answered example). To demo every answer state without a
// backend, swap in another example based on the question. Never runs against the real API.
const MOCK_VARIANTS: [RegExp, string][] = [
  [/incident|whistleblow|investigation/i, "ask_restricted"],
  [/meal|food|per diem/i, "ask_conflict"],
  [/exception|auto(matic)?(ally)? approv/i, "ask_abstained"],
];
const STOPWORDS = new Set(
  "a an the is are was were be do does did can could what whats when where which who how why of on in at for to my i it this that s".split(" "),
);
const mockFiles = import.meta.glob("../mocks/monika/ask_*.json", { import: "default" });

async function pickMockVariant(body: AskRequest, res: AskResponse): Promise<AskResponse> {
  if (!USE_MOCKS) return res;
  const contentWords = (body.question.toLowerCase().match(/[a-z]+/g) ?? []).filter((w) => !STOPWORDS.has(w));
  const name = contentWords.length < 2 ? "ask_ambiguous" : MOCK_VARIANTS.find(([re]) => re.test(body.question))?.[1];
  const load = name ? mockFiles[`../mocks/monika/${name}.json`] : undefined;
  return load ? ((await load()) as AskResponse) : res;
}
