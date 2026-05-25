import { warden } from "@/lib/api";
import type { AssertionSummary } from "@/lib/types";
import { PageHeader } from "@/components/PageHeader";
import { MemoryAssertionsTable } from "./MemoryAssertionsTable";

export const dynamic = "force-dynamic";

export default async function MemoryPage() {
  let assertions: AssertionSummary[] = [];
  let error: string | null = null;
  try {
    assertions = await warden.listAssertions(undefined, undefined, 100);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  const avgTrust =
    assertions.length > 0
      ? assertions.reduce((sum, a) => sum + a.trust_score, 0) / assertions.length
      : 0;
  const verifiedCount = assertions.filter((a) => a.verification !== "unverified").length;

  return (
    <>
      <PageHeader
        title="Semantic Memory"
        description="Governed assertions with trust scores and verification status"
        actions={
          <div className="rounded-md border border-warden-border bg-warden-bg px-3 py-1.5 font-mono text-xs text-warden-muted">
            {assertions.length} assertions · avg trust {avgTrust.toFixed(2)} · {verifiedCount}{" "}
            verified
          </div>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {assertions.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No assertions yet</p>
          <p className="mt-2 text-sm text-warden-muted">
            Assertions are created when agents request governed memory writes via the API.
          </p>
        </div>
      ) : (
        <MemoryAssertionsTable initialAssertions={assertions} />
      )}
    </>
  );
}
