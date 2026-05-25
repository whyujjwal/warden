import { Suspense } from "react";
import { KillSwitchClient } from "./KillSwitchClient";

export default function KillSwitchPage() {
  return (
    <Suspense fallback={<p className="text-warden-muted">Loading…</p>}>
      <KillSwitchClient />
    </Suspense>
  );
}
