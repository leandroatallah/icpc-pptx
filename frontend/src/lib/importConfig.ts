import type { Block, FormState } from "./types";

const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

export interface ImportResult {
  state: FormState;
  warnings: string[];
}

function asRecord(v: unknown): Record<string, unknown> | null {
  return typeof v === "object" && v !== null ? (v as Record<string, unknown>) : null;
}

function toSongBlock(item: Record<string, unknown>): Block {
  const songId = (item.songId ?? null) as number | string | null;
  const paragraphs = Array.isArray(item.paragraphs)
    ? (item.paragraphs as unknown[]).map(String)
    : undefined;
  const isBlank = songId === null;
  return {
    id: uid(),
    type: "song",
    songId: isBlank ? null : (songId as number | string),
    customTitle: typeof item.customTitle === "string" ? item.customTitle : "",
    paragraphs: paragraphs ?? (isBlank ? [""] : undefined),
    isKids: item.isKids === true,
    isBlank,
  };
}

function toBlock(item: unknown): Block {
  const r = asRecord(item);
  if (!r || typeof r.type !== "string") {
    throw new Error("Bloco sem 'type' válido no programa.");
  }
  switch (r.type) {
    case "song":
      return toSongBlock(r);
    case "reading":
      return { id: uid(), type: "reading", reference: String(r.reference ?? "") };
    case "title":
      // Formato antigo: bloco "title" funde-se no bloco único "text".
      return {
        id: uid(),
        type: "text",
        subtitle: typeof r.subtitle === "string" ? r.subtitle : "",
        title: String(r.title ?? ""),
        body: typeof r.body === "string" ? r.body : "",
      };
    case "text":
      return {
        id: uid(),
        type: "text",
        subtitle: typeof r.subtitle === "string" ? r.subtitle : "",
        title: typeof r.title === "string" ? r.title : "",
        body: String(r.body ?? ""),
      };
    case "supper":
      return {
        id: uid(),
        type: "supper",
        notes: typeof r.notes === "string" ? r.notes : "",
      };
    case "kyrie":
      // Formato antigo: bloco "kyrie" vira o cântico Kyrie (A3).
      return {
        id: uid(),
        type: "song",
        songId: "A3",
        customTitle: "",
        paragraphs: undefined,
        isKids: false,
        isBlank: false,
      };
    default:
      throw new Error(`Tipo de bloco desconhecido: "${r.type}".`);
  }
}

/**
 * Parses a pasted/uploaded config.json into editor state.
 * Accepts only the canonical ordered-`program` format.
 */
export function parseConfigJson(raw: string): ImportResult {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error("Conteúdo inválido: não é um JSON.");
  }
  const root = asRecord(parsed);
  const data = root ? asRecord(root.data) : null;
  if (!data) throw new Error("Seção 'data' ausente no JSON.");
  if (!Array.isArray(data.program)) {
    throw new Error("Formato não reconhecido: esperado 'program'.");
  }
  const program = data.program as unknown[];
  return {
    state: {
      title: typeof data.title === "string" ? data.title : "",
      program: program.map(toBlock),
    },
    warnings: [],
  };
}
