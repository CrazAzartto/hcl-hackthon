// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// Document library: GET /documents with family/status filters and debounced title search.
import { useQuery } from "@tanstack/react-query";
import { FileText, Search, Upload as UploadIcon } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listDocuments, listFamilies, queryKeys } from "../api/documents";
import type { DocumentOut } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { StatusBadge, VersionBadge, VisibilityBadge } from "../components/docs/DocBadges";
import { Button, Card, EmptyState, ErrorState, Input, PageHeader, Select, Skeleton } from "../components/ui";
import { useDebouncedValue } from "../hooks/useDebouncedValue";
import { formatDate } from "../lib/format";
import { compareUrl } from "../lib/versions";

const STATUS_OPTIONS = [
  { value: "approved", label: "Approved" },
  { value: "draft", label: "Draft" },
  { value: "superseded", label: "Superseded" },
  { value: "unknown", label: "Unknown" },
];

export default function LibraryPage() {
  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const [family, setFamily] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const q = useDebouncedValue(search.trim(), 300);

  const filters = { family, status, q };
  const docs = useQuery({
    queryKey: [...queryKeys.documents, filters],
    queryFn: () => listDocuments(filters),
  });
  const families = useQuery({ queryKey: queryKeys.families, queryFn: listFamilies });

  const familyOptions = (families.data ?? []).map((f) => ({ value: f.family, label: f.family }));
  // family -> /compare?a=&b= for families with 2+ versions (shown next to the family name)
  const compareLinks = new Map(
    (families.data ?? []).flatMap((f) => {
      const url = compareUrl(f.versions);
      return url ? [[f.family, url] as const] : [];
    }),
  );
  const hasFilters = Boolean(family || status || q);
  const items = docs.data?.items ?? [];

  function clearFilters() {
    setFamily("");
    setStatus("");
    setSearch("");
  }

  return (
    <>
      <PageHeader
        title="Document library"
        description="Policy documents you have access to. Superseded versions are kept for history."
        actions={
          hasRole(["admin"]) && (
            <Button onClick={() => navigate("/upload")}>
              <UploadIcon className="h-4 w-4" aria-hidden /> Upload document
            </Button>
          )
        }
      />

      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_200px_180px]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
          <Input
            aria-label="Search by title"
            placeholder="Search by title"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <Select
          aria-label="Filter by family"
          placeholder="All families"
          options={familyOptions}
          value={family}
          onChange={(e) => setFamily(e.target.value)}
        />
        <Select
          aria-label="Filter by status"
          placeholder="All statuses"
          options={STATUS_OPTIONS}
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        />
      </div>

      {docs.isPending ? (
        <LoadingTable />
      ) : docs.isError ? (
        <ErrorState title="Couldn't load documents" error={docs.error} onRetry={() => docs.refetch()} />
      ) : items.length === 0 ? (
        hasFilters ? (
          <EmptyState
            icon={Search}
            title="No documents match"
            description="Try a different title or clear the filters."
            action={<Button variant="secondary" onClick={clearFilters}>Clear filters</Button>}
          />
        ) : (
          <EmptyState icon={FileText} title="No documents yet" description="Uploaded policies will appear here." />
        )
      ) : (
        <>
          <p className="mb-2 text-xs text-ink-muted">
            {items.length} document{items.length === 1 ? "" : "s"}
          </p>
          <DocTable docs={items} compareLinks={compareLinks} />
          <DocCards docs={items} />
        </>
      )}
    </>
  );
}

function DocTable({ docs, compareLinks }: { docs: DocumentOut[]; compareLinks: Map<string, string> }) {
  return (
    <Card className="hidden overflow-x-auto md:block">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-slate-50 text-xs font-medium uppercase tracking-wide text-ink-muted">
          <tr>
            <th scope="col" className="px-4 py-3">Title</th>
            <th scope="col" className="px-4 py-3">Family</th>
            <th scope="col" className="px-4 py-3">Version</th>
            <th scope="col" className="px-4 py-3">Status</th>
            <th scope="col" className="px-4 py-3">Visibility</th>
            <th scope="col" className="px-4 py-3">Effective</th>
            <th scope="col" className="px-4 py-3 text-right">Chunks</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {docs.map((d) => (
            <tr key={d.id} className="transition-colors hover:bg-slate-50">
              <td className="px-4 py-3">
                <Link
                  to={`/documents/${d.id}`}
                  className="font-medium text-ink hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  {d.title}
                </Link>
                {d.ingest_warnings.length > 0 && (
                  <p className="mt-0.5 text-xs text-amber-700">{d.ingest_warnings.length} ingest warning(s)</p>
                )}
              </td>
              <td className="px-4 py-3 text-ink-muted">
                {d.family}
                {compareLinks.has(d.family) && (
                  <Link
                    to={compareLinks.get(d.family)!}
                    className="ml-2 text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    Compare versions
                  </Link>
                )}
              </td>
              <td className="px-4 py-3"><VersionBadge version={d.version} /></td>
              <td className="px-4 py-3"><StatusBadge status={d.status} /></td>
              <td className="px-4 py-3"><VisibilityBadge visibility={d.visibility} /></td>
              <td className="whitespace-nowrap px-4 py-3 text-ink-muted">{formatDate(d.effective_date)}</td>
              <td className="px-4 py-3 text-right tabular-nums text-ink-muted">{d.chunk_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function DocCards({ docs }: { docs: DocumentOut[] }) {
  return (
    <ul className="space-y-3 md:hidden">
      {docs.map((d) => (
        <li key={d.id}>
          <Link
            to={`/documents/${d.id}`}
            className="block rounded border border-border bg-surface p-4 shadow-sm transition-colors hover:border-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-medium text-ink">{d.title}</p>
                <p className="text-xs text-ink-muted">{d.family}</p>
              </div>
              <VersionBadge version={d.version} />
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <StatusBadge status={d.status} />
              <VisibilityBadge visibility={d.visibility} />
              <span className="text-xs text-ink-muted">
                Effective {formatDate(d.effective_date)} · {d.chunk_count} chunks
              </span>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function LoadingTable() {
  return (
    <Card className="p-4" role="status" aria-label="Loading documents">
      <div className="space-y-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="flex items-center gap-4">
            <Skeleton className="h-4 w-1/4" />
            <Skeleton className="h-4 w-1/6" />
            <Skeleton className="h-5 w-12" />
            <Skeleton className="h-5 w-20" />
            <Skeleton className="h-5 w-20" />
            <Skeleton className="ml-auto h-4 w-16" />
          </div>
        ))}
      </div>
    </Card>
  );
}
