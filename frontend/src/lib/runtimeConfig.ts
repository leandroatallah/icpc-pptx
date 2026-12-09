/** Runtime feature flags served by the backend at GET /api/config. */
export interface RuntimeConfig {
  pdfEnabled: boolean;
}

let cache: RuntimeConfig | null = null;

export function clearRuntimeConfigCache(): void {
  cache = null;
}

export async function loadRuntimeConfig(): Promise<RuntimeConfig> {
  if (cache) return cache;
  const res = await fetch("/api/config");
  if (!res.ok) {
    throw new Error(`Falha ao carregar configuração (HTTP ${res.status})`);
  }
  const data = (await res.json()) as { pdfEnabled?: unknown };
  cache = { pdfEnabled: data.pdfEnabled === true };
  return cache;
}
