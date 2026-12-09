import { currentIdToken } from "./firebase";

/** POST canonical program[] config to backend and download resulting PPTX. Same-origin: works in dev (Vite proxy) and prod (FastAPI serves dist/). */
export interface GenerateResult {
  blob: Blob;
  filename: string;
  slides: number | null;
  warnings: string[];
}

function parseWarnings(header: string | null): string[] {
  if (!header) return [];
  try {
    const parsed: unknown = JSON.parse(header);
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
}

export async function generatePptx(
  config: unknown,
  options: { skipCover?: boolean } = {},
): Promise<GenerateResult> {
  const url = options.skipCover ? "/api/generate?skip_cover=true" : "/api/generate";
  const token = await currentIdToken();
  const res = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(config),
  });
  if (!res.ok) {
    let detail = "";
    try {
      const data = await res.json();
      detail = typeof data?.detail === "string" ? data.detail : "";
    } catch {
      // non-JSON error body: keep generic message
    }
    throw new Error(detail || `Falha ao gerar PPTX (HTTP ${res.status})`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const slidesRaw = res.headers.get("X-ICPC-Slides");
  return {
    blob,
    filename: match?.[1] ?? "apresentacao.pptx",
    slides: slidesRaw !== null ? Number(slidesRaw) : null,
    warnings: parseWarnings(res.headers.get("X-ICPC-Warnings")),
  };
}

export function downloadBlob(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
