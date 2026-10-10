import type { FormState } from "./types";

const KEY = "icpc-config-draft-v3";

export function loadDraft(): FormState | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as FormState;
    if (!parsed || !Array.isArray(parsed.program)) return null;
    // Migração: bloco antigo "title" funde-se no bloco único "text".
    const program = parsed.program.map((b) => {
      const r = b as unknown as Record<string, unknown>;
      if (r.type === "title") {
        return {
          id: String(r.id ?? ""),
          type: "text",
          subtitle: typeof r.subtitle === "string" ? r.subtitle : "",
          title: typeof r.title === "string" ? r.title : "",
          body: typeof r.body === "string" ? r.body : "",
        };
      }
      return b;
    });
    return { title: parsed.title ?? "", program } as FormState;
  } catch {
    return null;
  }
}

export function saveDraft(state: FormState): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // storage full or unavailable: draft persistence is best-effort
  }
}

export function clearDraft(): void {
  localStorage.removeItem(KEY);
}
