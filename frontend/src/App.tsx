import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./layout/AppShell";
import AskPage from "./pages/Ask";
import AuditPage from "./pages/Audit";
import ComparePage from "./pages/Compare";
import DocumentDetailPage from "./pages/DocumentDetail";
import LibraryPage from "./pages/Library";
import LoginPage from "./pages/Login";
import MetricsPage from "./pages/Metrics";
import UploadPage from "./pages/Upload";
import VersionsPage from "./pages/Versions";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<AppShell />}>
        <Route path="/" element={<Navigate to="/ask" replace />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/upload" element={<UploadPage />} />
        <Route path="/documents/:id" element={<DocumentDetailPage />} />
        <Route path="/versions" element={<VersionsPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/metrics" element={<MetricsPage />} />
        <Route path="*" element={<Navigate to="/ask" replace />} />
      </Route>
    </Routes>
  );
}
