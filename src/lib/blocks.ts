import type { Block, BlockType, FormState } from "./types";

export const BLOCK_LABELS: Record<BlockType, string> = {
  song: "Cântico",
  reading: "Leitura",
  title: "Título",
  text: "Texto",
  supper: "Ceia",
};

const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

export function createBlock(type: BlockType): Block {
  switch (type) {
    case "song":
      return { id: uid(), type, songId: null, isKids: false, isBlank: true, customTitle: "", paragraphs: [""] };
    case "reading":
      return { id: uid(), type, reference: "" };
    case "title":
      return { id: uid(), type, title: "", subtitle: "" };
    case "text":
      return { id: uid(), type, title: "", body: "" };
    case "supper":
      return { id: uid(), type, notes: "" };
  }
}

/** Blank starting state: title + supper + no blocks. */
export function emptyForm(): FormState {
  return { title: "", supper: false, program: [] };
}
