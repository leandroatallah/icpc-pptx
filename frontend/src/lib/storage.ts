import type { FormState } from "./types";

const KEY = "icpc-config-draft-v3";

export function loadDraft(): FormState | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    return JSON.parse(raw) as FormState;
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
