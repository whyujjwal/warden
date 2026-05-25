import { warden } from "@/lib/api";
import type { ApprovalSummary } from "@/lib/types";
import { ApprovalCard } from "@/components/ApprovalCard";
import { PageHeader } from "@/components/PageHeader";

export const dynamic = "force-dynamic";

export default async function InboxPage({
  searchParams,
}: {
  searchParams: Promise<{ filter?: string }>;
}) {
  const { filter } = await searchParams;
  const status = filter === "history" ? "all" : "pending";

  let approvals: ApprovalSummary[] = [];
  let error: string | null = null;
  try {
    approvals = await warden.approvals(status);
  } catch (e) {
    error = e instanceof Error ? e.message : "API error";
  }

  return (
    <>
      <PageHeader
        title="Approval Inbox"
        description="Human-in-the-loop decisions for gated agent actions"
        actions={
          <>
            <a href="/inbox" className="btn-ghost">
              Pending
            </a>
            <a href="/inbox?filter=history" className="btn-ghost">
              History
            </a>
          </>
        }
      />

      {error && (
        <div className="mb-6 rounded-lg border border-red-900/40 bg-red-950/20 px-4 py-3 text-sm text-warden-danger">
          {error}
        </div>
      )}

      {approvals.length === 0 ? (
        <div className="panel px-6 py-16 text-center">
          <p className="font-mono text-warden-muted">No {filter === "history" ? "historical" : "pending"} approvals</p>
          <p className="mt-2 text-sm text-warden-muted">
            Trigger one from <a href="/simulate" className="text-warden-accent underline">Simulate</a>
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((a, i) => (
            <div key={a.id} style={{ animationDelay: `${i * 60}ms` }}>
              <ApprovalCard approval={a} />
            </div>
          ))}
        </div>
      )}
    </>
  );
}
