// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Typed calls for auth + documents (ARCHITECTURE §6.1–6.8). All go through client.ts.
import { get, post, postForm, qs } from "./client";
import type {
  ChunkListResponse,
  DocumentDetail,
  DocumentListResponse,
  DocumentUploadFields,
  DocumentUploadResponse,
  FamiliesResponse,
  LoginRequest,
  LoginResponse,
  User,
} from "./types";

export const login = (body: LoginRequest) => post<LoginResponse>("/auth/login", body);
export const getMe = () => get<User>("/auth/me");

export interface DocumentFilters {
  family?: string;
  status?: string;
  q?: string;
}
export const listDocuments = (f: DocumentFilters) => get<DocumentListResponse>(`/documents${qs({ ...f })}`);
export const getDocument = (id: number) => get<DocumentDetail>(`/documents/${id}`);
export const listChunks = (id: number, section?: string) =>
  get<ChunkListResponse>(`/documents/${id}/chunks${qs({ section })}`);
export const listFamilies = () => get<FamiliesResponse>("/families");

/** Multipart upload. Empty optional fields are left out so the backend treats them as missing. */
export function uploadDocument(file: File, fields: DocumentUploadFields) {
  const form = new FormData();
  form.append("file", file);
  for (const [key, value] of Object.entries(fields)) {
    if (value !== undefined && value !== null && String(value).trim() !== "") form.append(key, String(value).trim());
  }
  return postForm<DocumentUploadResponse>("/documents", form);
}

/** React Query cache keys, shared so pages can invalidate each other. */
export const queryKeys = {
  documents: ["documents"] as const,
  families: ["families"] as const,
};
