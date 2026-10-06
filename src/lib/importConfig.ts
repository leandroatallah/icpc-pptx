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

function toSongBlock(item: Record<string, unknown>, isKids: boolean): Block {
  const songId = (item.songId ?? null) as number | string | null;
  const paragraphs = Array.isArray(item.paragraphs)
    ? (item.paragraphs as unknown[]).map(String)
    : undefined;
  const isBlank = songId === null || (item.isBlank as boolean) === true;
  return {
    id: uid(),
    type: "song",
    songId: isBlank ? null : (songId as number | string),
    customTitle: typeof item.customTitle === "string" ? item.customTitle : "",
    paragraphs: paragraphs ?? (isBlank ? [""] : undefined),
    isKids: (item.isKids as boolean) === true || isKids,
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
      return toSongBlock(r, false);
    case "reading":
      return { id: uid(), type: "reading", reference: String(r.reference ?? "") };
    case "title":
      return {
        id: uid(),
        type: "title",
        title: String(r.title ?? ""),
        subtitle: typeof r.subtitle === "string" ? r.subtitle : "",
      };
    case "text":
      return {
        id: uid(),
        type: "text",
        title: typeof r.title === "string" ? r.title : "",
        body: String(r.body ?? ""),
      };
    case "supper":
      return {
        id: uid(),
        type: "supper",
        notes: typeof r.notes === "string" ? r.notes : "",
      };
    default:
      throw new Error(`Tipo de bloco desconhecido: "${r.type}".`);
  }
}

function fromNewFormat(data: Record<string, unknown>): ImportResult {
  const program = data.program as unknown[];
  return {
    state: {
      title: typeof data.title === "string" ? data.title : "",
      supper: data.supper === true,
      program: program.map(toBlock),
    },
    warnings: [],
  };
}

function fromLegacy(data: Record<string, unknown>): ImportResult {
  const music = (Array.isArray(data.music) ? data.music : []) as Array<number | string>;
  const childMusic = (Array.isArray(data.child_music) ? data.child_music : []) as Array<
    number | string
  >;
  const read = (Array.isArray(data.read) ? data.read : []) as unknown[];
  const warnings: string[] = [];
  if (music.length + read.length > 0) {
    warnings.push(
      "Ordem original entre cânticos e leituras não existe no formato legado; cânticos vêm primeiro — reordene se preciso.",
    );
  }
  const program: Block[] = [
    ...music.map((songId) => toSongBlock({ songId, isKids: false }, false)),
    ...childMusic.map((songId) => toSongBlock({ songId, isKids: true }, true)),
    ...read.map((reference) => toBlock({ type: "reading", reference: String(reference) })),
  ];
  return {
    state: {
      title: typeof data.title === "string" ? data.title : "",
      supper: data.supper === true,
      program,
    },
    warnings,
  };
}

/**
 * Parses a pasted/uploaded config.json into editor state.
 * Accepts the new ordered-`program` format and the legacy
 * `music/child_music/read` format.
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
  if (Array.isArray(data.program)) return fromNewFormat(data);
  if (Array.isArray(data.music) || Array.isArray(data.child_music) || Array.isArray(data.read)) {
    return fromLegacy(data);
  }
  throw new Error("Formato não reconhecido: esperado 'program' (novo) ou 'music/read' (legado).");
}
