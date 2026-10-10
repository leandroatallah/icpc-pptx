import { BLOCK_LABELS } from "./blocks";
import type { Block, FormState } from "./types";

export interface FieldError {
  /** "title" | "program" */
  key: string;
  message: string;
}

/** Per-block messages (shown inline on the card). */
export function songCandidates(songId: number | string, isKids: boolean): string[] {
  const raw = String(songId);
  if (/^[AC]\d+$/i.test(raw)) return [raw.toUpperCase()];
  return isKids ? [`C${raw}`, raw] : [`A${raw}`, raw];
}

export function validateBlock(b: Block, catalogIds: Set<string>): string[] {
  switch (b.type) {
    case "song": {
      if (b.isBlank) {
        const msgs: string[] = [];
        if (!b.customTitle?.trim()) msgs.push("Cântico em branco precisa de título.");
        if (!b.paragraphs?.some((p) => p.trim())) {
          msgs.push("Adicione ao menos um parágrafo com texto.");
        }
        return msgs;
      }
      if (b.songId === null) return ["Selecione um cântico ou crie em branco."];
      const known = songCandidates(b.songId, b.isKids).some((c) => catalogIds.has(c));
      if (!known) {
        return ["Cântico fora do catálogo."];
      }
      return [];
    }
    case "reading":
      return b.reference.trim() ? [] : ["Leitura precisa de referência."];
    case "text": {
      const hasTitle = (b.title ?? "").trim() !== "";
      const hasSubtitle = (b.subtitle ?? "").trim() !== "";
      const hasBody = b.body.trim() !== "";
      if (!hasTitle && !hasSubtitle && !hasBody) return ["Texto do bloco está vazio."];
      return [];
    }
    case "supper":
      return [];
  }
}

/** Global form messages (shown in the summary box + footer count). */
export function validateFormFields(state: FormState): FieldError[] {
  const errors: FieldError[] = [];
  if (!state.title.trim()) {
    errors.push({ key: "title", message: "Título é obrigatório." });
  }
  if (state.program.length === 0) {
    errors.push({ key: "program", message: "O programa precisa de ao menos um bloco." });
  }
  return errors;
}

/** One actionable problem, with a human-readable location label. */
export interface Issue {
  key: string;
  /** e.g. "Título", "Programa", "Bloco 3 · Cântico" */
  label: string;
  message: string;
}

const FIELD_LABELS: Record<string, string> = {
  title: "Título",
  program: "Programa",
};

/** All issues with location labels (drives the issues modal). */
export function collectIssues(state: FormState, catalogIds: Set<string>): Issue[] {
  const issues: Issue[] = validateFormFields(state).map((e) => ({
    ...e,
    label: FIELD_LABELS[e.key] ?? e.key,
  }));
  state.program.forEach((b, i) => {
    const label = `Bloco ${i + 1} · ${BLOCK_LABELS[b.type]}`;
    for (const message of validateBlock(b, catalogIds)) {
      issues.push({ key: `block:${b.id}`, label, message });
    }
  });
  const seen = new Set<string>();
  state.program.forEach((b) => {
    if (b.type === "song" && !b.isBlank && b.songId !== null) {
      const key = songCandidates(b.songId, b.isKids)[0];
      if (seen.has(key)) {
        issues.push({
          key: `dupe:${key}`,
          label: "Programa",
          message: "Cântico repetido no programa.",
        });
      }
      seen.add(key);
    }
  });
  return issues;
}

/** Flat message list (back-compat for counts). */
export function validateForm(
  state: FormState,
  catalogIds: Set<string>,
): string[] {
  return [...new Set(collectIssues(state, catalogIds).map((i) => i.message))];
}
