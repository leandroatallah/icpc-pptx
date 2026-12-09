import { currentIdToken } from "./firebase";

/**
 * Client for POST /api/pdf-extract.
 *
 * Sends the PDF file to the backend, which runs the Claude tool-call loop
 * and returns the canonical config.json string.
 */

export interface PdfExtractResult {
  configJson: string;
}

export class PdfExtractError extends Error {
  status: number | undefined;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "PdfExtractError";
    this.status = status;
  }
}

export async function extractConfigFromPdf(
  file: File,
  signal?: AbortSignal,
): Promise<PdfExtractResult> {
  const form = new FormData();
  form.append("file", file);

  const token = await currentIdToken();
  const res = await fetch("/api/pdf-extract", {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
    signal,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore parse error, keep generic message
    }
    throw new PdfExtractError(detail, res.status);
  }

  const data = (await res.json()) as { config_json: string };
  if (!data.config_json) {
    throw new PdfExtractError("Resposta inválida do servidor (config_json ausente).");
  }
  return { configJson: data.config_json };
}
