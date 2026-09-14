"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { api, type UploadHistoryRow } from "@/lib/api";
import { DEV_USER_ID } from "@/lib/dev-session";

interface UploadReport {
  status: string;
  ingested: number;
  updated: number;
  skipped: number;
  skip_reasons: string[];
  reason?: string;
}

export default function AdminUploadPage() {
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [report, setReport] = useState<UploadReport | null>(null);
  const [history, setHistory] = useState<UploadHistoryRow[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  const loadHistory = () => {
    api.getUploadHistory().then((r) => setHistory(r.uploads));
  };
  useEffect(loadHistory, []);

  const handleFile = useCallback(async (file: File) => {
    if (!file.name.endsWith(".csv")) return;
    setUploading(true);
    setReport(null);
    try {
      const result = (await api.uploadCsv(file, DEV_USER_ID)) as UploadReport;
      setReport(result);
      loadHistory();
    } finally {
      setUploading(false);
    }
  }, []);

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <h1 className="text-lg font-semibold">Admin — CSV Upload</h1>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer.files[0];
            if (file) handleFile(file);
          }}
          onClick={() => inputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-12 text-center transition-colors ${
            dragging ? "border-primary bg-primary/5" : "border-border hover:border-foreground/30"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
          />
          <p className="text-sm text-foreground">{uploading ? "Ingesting…" : "Drop this week's trends CSV here"}</p>
          <p className="mt-1 text-xs text-muted-foreground">or click to browse</p>
        </div>

        {report && (
          <div className={`rounded-lg border p-4 text-sm ${report.status === "rejected" ? "border-destructive/40 bg-destructive/5" : "border-border bg-card"}`}>
            {report.status === "rejected" ? (
              <p className="text-destructive">{report.reason}</p>
            ) : (
              <>
                <p className="tabular-nums">
                  {report.ingested} ingested · {report.updated} updated · {report.skipped} skipped
                </p>
                {report.skip_reasons.length > 0 && (
                  <ul className="mt-2 space-y-0.5 text-xs text-muted-foreground">
                    {report.skip_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        )}

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Upload history</div>
          {history.length === 0 && <p className="text-xs text-muted-foreground">No uploads yet.</p>}
          <div className="space-y-2">
            {history.map((h) => (
              <div key={h.upload_id} className="flex items-center justify-between text-xs">
                <div>
                  <span className="text-foreground">{h.filename}</span>
                  <span className="ml-2 text-muted-foreground">{new Date(h.timestamp).toLocaleString()}</span>
                </div>
                <span className="tabular-nums text-muted-foreground">
                  {h.ingested}↑ {h.updated}↻ {h.skipped}⨯
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
