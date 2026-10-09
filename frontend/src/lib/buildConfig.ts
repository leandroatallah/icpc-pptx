import type { Block, FormState } from "./types";

export const FILES = {
  template: "data/ICPC_Culto_Dominical_Template.pptx",
  songs: "data/ICPC_Canticos.pptx",
  bible: "data/acf.json",
} as const;

/** Serialize one editor block to its output shape (drops the internal id). */
function serializeBlock(b: Block): Record<string, unknown> {
  switch (b.type) {
    case "song":
      return {
        type: "song",
        songId: b.songId,
        isKids: b.isKids,
        ...(b.isBlank
          ? { customTitle: b.customTitle ?? "", paragraphs: b.paragraphs ?? [] }
          : {}),
      };
    case "reading":
      return { type: "reading", reference: b.reference };
    case "title":
      return { type: "title", title: b.title, ...(b.subtitle ? { subtitle: b.subtitle } : {}) };
    case "text":
      return {
        type: "text",
        ...(b.title ? { title: b.title } : {}),
        body: b.body,
      };
    case "supper":
      return { type: "supper", ...(b.notes ? { notes: b.notes } : {}) };
  }
}

/** Canonical ordered-blocks format. Key order: files, data, title, program. */
export function buildConfig(state: FormState): Record<string, unknown> {
  return {
    files: { ...FILES },
    data: {
      title: state.title,
      program: state.program.map(serializeBlock),
    },
  };
}

export function toJson(value: unknown): string {
  return JSON.stringify(value, null, 2);
}
