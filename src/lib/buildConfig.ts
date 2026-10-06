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

/** New ordered-blocks format (standard). Key order: files, data, title, supper, program. */
export function buildNewConfig(state: FormState): Record<string, unknown> {
  return {
    files: { ...FILES },
    data: {
      title: state.title,
      supper: state.supper,
      program: state.program.map(serializeBlock),
    },
  };
}

/**
 * Legacy format for the current backend (compatibility).
 * Key order: files, data, week, music, child_music, read, supper.
 * `week` is a fixed "00" placeholder until the backend owns it.
 */
export function buildLegacyConfig(state: FormState): Record<string, unknown> {
  const music: Array<number | string> = [];
  const child_music: Array<number | string> = [];
  const read: string[] = [];
  for (const b of state.program) {
    if (b.type === "song" && b.songId !== null) {
      (b.isKids ? child_music : music).push(b.songId);
    } else if (b.type === "reading") {
      read.push(b.reference);
    }
  }
  return {
    files: { ...FILES },
    data: {
      week: "00",
      music,
      child_music,
      read,
      supper: state.supper,
    },
  };
}

export function toJson(value: unknown): string {
  return JSON.stringify(value, null, 2);
}
