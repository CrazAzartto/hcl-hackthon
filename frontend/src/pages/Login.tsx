// Placeholder (S0). Replaced by the page owner (S5 adds the real sign-in form).
import { FileSearch, LogIn } from "lucide-react";
import { Link } from "react-router-dom";
import { Card, CardBody, EmptyState } from "../components/ui";

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center justify-center gap-2">
          <FileSearch className="h-6 w-6 text-primary" aria-hidden />
          <span className="text-xl font-semibold tracking-tight text-ink">PolicyLens</span>
        </div>
        <Card>
          <CardBody>
            <EmptyState
              icon={LogIn}
              title="Sign-in coming soon"
              description={
                <>
                  The login form is being built.{" "}
                  <Link to="/ask" className="font-medium text-primary hover:underline">
                    Continue to the app
                  </Link>
                </>
              }
            />
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
