"use client";

import type { ExperimentReport } from "@/lib/types";

export function DownloadReportButton({ report }: { report: ExperimentReport }) {
  function download() {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `warden-experiment-${report.generated_at.slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <button className="btn-ghost" onClick={download}>
      Download JSON
    </button>
  );
}
