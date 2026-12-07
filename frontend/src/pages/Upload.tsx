// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Admin upload: file (drag-and-drop or picker) + metadata → multipart POST /documents → result card.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle, CheckCircle2, FileUp, ShieldAlert, X } from "lucide-react";
import { useRef, useState, type DragEvent, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError, errorMessage } from "../api/client";
import { listFamilies, queryKeys, uploadDocument } from "../api/documents";
import type { DocumentUploadFields, DocumentUploadResponse } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { StatusBadge, VersionBadge, VisibilityBadge } from "../components/docs/DocBadges";
import { Button, Card, CardBody, CardHeader, EmptyState, Input, PageHeader, Select, useToast } from "../components/ui";

const MAX_MB = 10;
const ALLOWED_EXT = ["pdf", "docx", "txt"];

const EMPTY_FORM: DocumentUploadFields = {
  title: "",
  family: "",
  version: "",
  effective_date: "",
  status: "approved",
  visibility: "internal",
};

/** Returns an error message, or null when the file is acceptable. */
function validateFile(file: File): string | null {
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  if (!ALLOWED_EXT.includes(ext)) return "File type must be PDF, DOCX or TXT.";
  if (file.size > MAX_MB * 1024 * 1024) return `File is larger than ${MAX_MB} MB.`;
  if (file.size === 0) return "File is empty.";
  return null;
}

function formatSize(bytes: number) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** "travel_policy-v2.pdf" → "Travel policy v2" (a helpful default title). */
function titleFromFileName(name: string) {
  const base = name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
  return base.charAt(0).toUpperCase() + base.slice(1);
}

export default function UploadPage() {
  const { hasRole } = useAuth();
  if (!hasRole(["admin"])) {
    return (
      <>
        <PageHeader title="Upload document" />
        <EmptyState
          icon={ShieldAlert}
          title="Admins only"
          description="You don't have permission to upload documents. Ask an administrator to add the policy."
          action={<Link to="/library" className="text-sm font-medium text-primary hover:underline">Back to library</Link>}
        />
      </>
    );
  }
  return <UploadForm />;
}

function UploadForm() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);

  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [form, setForm] = useState<DocumentUploadFields>(EMPTY_FORM);
  const [result, setResult] = useState<DocumentUploadResponse | null>(null);

  const families = useQuery({ queryKey: queryKeys.families, queryFn: listFamilies });

  const mutation = useMutation({
    mutationFn: () => uploadDocument(file!, form),
    onSuccess: (doc) => {
      setResult(doc);
      toast.success(`"${doc.title}" uploaded and indexed.`);
      queryClient.invalidateQueries({ queryKey: queryKeys.documents });
      queryClient.invalidateQueries({ queryKey: queryKeys.families });
    },
  });

  function pickFile(f: File | undefined) {
    if (!f) return;
    const err = validateFile(f);
    setFileError(err);
    setFile(err ? null : f);
    mutation.reset();
    if (!err && !form.title) setForm((prev) => ({ ...prev, title: titleFromFileName(f.name) }));
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    pickFile(e.dataTransfer.files[0]);
  }

  function set<K extends keyof DocumentUploadFields>(key: K, value: DocumentUploadFields[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      setFileError("Choose a file to upload.");
      return;
    }
    if (!form.title.trim() || !form.family.trim()) return;
    mutation.mutate();
  }

  function startOver() {
    setResult(null);
    setFile(null);
    setForm(EMPTY_FORM);
    mutation.reset();
  }

  if (result) return <UploadResult doc={result} onUploadAnother={startOver} />;

  const fieldError = serverFieldError(mutation.error);

  return (
    <>
      <PageHeader title="Upload document" description="Add a policy to the library. It is parsed, split into sections and indexed for search." />

      <form onSubmit={handleSubmit} noValidate className="grid gap-6 lg:grid-cols-[1fr_1fr]">
        {/* File */}
        <Card>
          <CardHeader title="File" description={`PDF, DOCX or TXT, up to ${MAX_MB} MB`} />
          <CardBody>
            <div
              role="button"
              tabIndex={0}
              aria-label="Choose a file or drag it here"
              onClick={() => inputRef.current?.click()}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className={clsx(
                "flex cursor-pointer flex-col items-center justify-center rounded border-2 border-dashed px-6 py-10 text-center transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                dragging ? "border-primary bg-primary-soft" : fileError ? "border-rose-300 bg-rose-50/40" : "border-border hover:border-primary/50 hover:bg-slate-50",
              )}
            >
              <FileUp className="mb-2 h-6 w-6 text-ink-muted" aria-hidden />
              <p className="text-sm font-medium text-ink">
                Drag a file here or <span className="text-primary">browse</span>
              </p>
              <p className="mt-1 text-xs text-ink-muted">One file at a time</p>
              <input
                ref={inputRef}
                type="file"
                accept=".pdf,.docx,.txt"
                className="sr-only"
                tabIndex={-1}
                onChange={(e) => {
                  pickFile(e.target.files?.[0]);
                  e.target.value = ""; // allow re-picking the same file
                }}
              />
            </div>

            {fileError && <p className="mt-2 text-xs text-danger" role="alert">{fileError}</p>}

            {file && (
              <div className="mt-3 flex items-center justify-between rounded border border-border px-3 py-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-ink">{file.name}</p>
                  <p className="text-xs text-ink-muted">{formatSize(file.size)}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setFile(null)}
                  aria-label="Remove file"
                  className="rounded p-1 text-ink-muted hover:bg-slate-100 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}
          </CardBody>
        </Card>

        {/* Metadata */}
        <Card>
          <CardHeader title="Details" description="Version and effective date drive which document answers cite." />
          <CardBody className="space-y-4">
            <Input
              label="Title"
              required
              value={form.title}
              onChange={(e) => set("title", e.target.value)}
              error={fieldError?.field === "title" ? fieldError.message : undefined}
            />
            <div>
              <Input
                label="Family"
                required
                list="family-options"
                placeholder="e.g. Travel Policy"
                hint="Use an existing family to register a new version of it."
                value={form.family}
                onChange={(e) => set("family", e.target.value)}
                error={fieldError?.field === "family" ? fieldError.message : undefined}
              />
              <datalist id="family-options">
                {(families.data ?? []).map((f) => (
                  <option key={f.family} value={f.family} />
                ))}
              </datalist>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Version"
                placeholder="e.g. 2.0"
                value={form.version}
                onChange={(e) => set("version", e.target.value)}
                error={fieldError?.field === "version" ? fieldError.message : undefined}
              />
              <Input
                label="Effective date"
                type="date"
                value={form.effective_date}
                onChange={(e) => set("effective_date", e.target.value)}
                error={fieldError?.field === "effective_date" ? fieldError.message : undefined}
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label="Status"
                value={form.status}
                onChange={(e) => set("status", e.target.value as DocumentUploadFields["status"])}
                options={[
                  { value: "approved", label: "Approved" },
                  { value: "draft", label: "Draft" },
                  { value: "superseded", label: "Superseded" },
                ]}
              />
              <Select
                label="Visibility"
                value={form.visibility}
                onChange={(e) => set("visibility", e.target.value as DocumentUploadFields["visibility"])}
                options={[
                  { value: "public", label: "Public: everyone" },
                  { value: "internal", label: "Internal: all employees" },
                  { value: "restricted", label: "Restricted: auditors and admins" },
                ]}
              />
            </div>
            {(!form.version || !form.effective_date) && (
              <p className="text-xs text-ink-muted">
                Without a version and effective date the document is stored as <em>unknown</em> and answers from it are flagged.
              </p>
            )}
          </CardBody>
        </Card>

        <div className="lg:col-span-2">
          {mutation.isError && <UploadError error={mutation.error} />}
          <div className="flex items-center justify-end gap-3">
            {mutation.isPending && <span className="text-sm text-ink-muted">Parsing and indexing, this can take a few seconds...</span>}
            <Button type="submit" loading={mutation.isPending} disabled={!file || !form.title.trim() || !form.family.trim()}>
              <FileUp className="h-4 w-4" aria-hidden /> Upload and index
            </Button>
          </div>
        </div>
      </form>
    </>
  );
}

/** For 422 VALIDATION_ERROR with details[0].field, returns the field name so the input can show it. */
function serverFieldError(error: unknown): { field: string; message: string } | null {
  if (!(error instanceof ApiError) || error.code !== "VALIDATION_ERROR") return null;
  const first = error.details[0] as { field?: string } | undefined;
  return first?.field ? { field: first.field, message: error.message } : null;
}

function UploadError({ error }: { error: unknown }) {
  let title = "Upload failed";
  let body: ReactNode = errorMessage(error);

  if (error instanceof ApiError) {
    if (error.code === "CONFLICT") {
      const existingId = (error.details[0] as { existing_id?: number } | undefined)?.existing_id;
      title = "This file is already in the library";
      body = (
        <>
          An identical file was uploaded before.{" "}
          {existingId && (
            <Link to={`/documents/${existingId}`} className="font-medium text-primary hover:underline">
              Open the existing document
            </Link>
          )}
        </>
      );
    } else if (error.code === "UNPROCESSABLE_DOCUMENT") {
      title = "No readable text found";
      body = "The file has no extractable text (it may be a scanned image). Upload a text-based PDF, DOCX or TXT.";
    } else if (error.code === "VALIDATION_ERROR") {
      title = "Check the form";
    } else if (error.code === "FORBIDDEN") {
      title = "Not allowed";
      body = "Only admins can upload documents.";
    }
  }

  return (
    <div role="alert" className="mb-4 flex items-start gap-3 rounded border border-rose-200 bg-rose-50 px-4 py-3">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden />
      <div>
        <p className="text-sm font-medium text-rose-800">{title}</p>
        <p className="mt-0.5 text-sm text-rose-700">{body}</p>
      </div>
    </div>
  );
}

function UploadResult({ doc, onUploadAnother }: { doc: DocumentUploadResponse; onUploadAnother: () => void }) {
  return (
    <>
      <PageHeader title="Upload complete" />
      <Card>
        <CardBody className="space-y-5 p-6">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" aria-hidden />
            <div>
              <p className="text-base font-semibold text-ink">{doc.title}</p>
              <p className="text-sm text-ink-muted">{doc.family}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <VersionBadge version={doc.version} />
                <StatusBadge status={doc.status} />
                <VisibilityBadge visibility={doc.visibility} />
              </div>
            </div>
          </div>

          <dl className="grid grid-cols-3 gap-4 rounded border border-border p-4 text-center">
            <Stat label="Sections" value={doc.sections.length} />
            <Stat label="Chunks indexed" value={doc.chunk_count} />
            <Stat label="Pages" value={doc.page_count ?? "—"} />
          </dl>

          {doc.ingest_warnings.length > 0 && (
            <div className="rounded border border-amber-200 bg-amber-50 px-4 py-3">
              <p className="flex items-center gap-2 text-sm font-medium text-amber-800">
                <AlertTriangle className="h-4 w-4" aria-hidden /> Warnings
              </p>
              <ul className="mt-1 list-disc pl-6 text-sm text-amber-800">
                {doc.ingest_warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {doc.superseded_doc_ids.length > 0 && (
            <p className="text-sm text-ink">
              This version supersedes{" "}
              {doc.superseded_doc_ids.map((id, i) => (
                <span key={id}>
                  {i > 0 && ", "}
                  <Link to={`/documents/${id}`} className="font-medium text-primary hover:underline">
                    document #{id}
                  </Link>
                </span>
              ))}
              . Answers will now cite this version.
            </p>
          )}

          <div>
            <p className="mb-2 text-sm font-medium text-ink">Sections found</p>
            {doc.sections.length === 0 ? (
              <p className="text-sm text-ink-muted">No section headings detected; the document is indexed as one block.</p>
            ) : (
              <ol className="divide-y divide-border rounded border border-border">
                {doc.sections.map((s, i) => (
                  <li key={`${s}-${i}`} className="px-3 py-2 text-sm text-ink">{s}</li>
                ))}
              </ol>
            )}
          </div>

          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="secondary" onClick={onUploadAnother}>Upload another</Button>
            <Link
              to={`/documents/${doc.id}`}
              className="inline-flex h-9 items-center rounded bg-primary px-4 text-sm font-medium text-white transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              View document
            </Link>
          </div>
        </CardBody>
      </Card>
    </>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div>
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-1 text-xl font-semibold tabular-nums text-ink">{value}</dd>
    </div>
  );
}
