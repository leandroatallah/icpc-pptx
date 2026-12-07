import type { Block, FormState } from "./types";

export const FILES = {
  template: "data/ICPC_Culto_Dominical_Template.pptx",
  bible: "data/acf.json",
} as const;

/** Serialize one editor block to its output shape (drops the internal id). */
function serializeBlock(b: Block): Record<string, unknown> {
  switch (b.type) {
    case "song":
      if (b.isBlank) {
        return {
          type: "song",
          songId: b.songId,
          customTitle: b.customTitle ?? "",
          paragraphs: b.paragraphs ?? [],
        };
      }
      // Catalog song: emit inline paragraphs only when the lyrics were edited
      // here, so untouched songs keep resolving from the database.
      return {
        type: "song",
        songId: b.songId,
        ...(b.lyricsEdited ? { paragraphs: b.paragraphs ?? [] } : {}),
      };
    case "reading":
      return { type: "reading", reference: b.reference };
    case "text":
      return {
        type: "text",
        ...(b.subtitle ? { subtitle: b.subtitle } : {}),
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
