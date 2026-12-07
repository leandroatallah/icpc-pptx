import type { Block, BlockType, FormState } from "./types";

export const BLOCK_LABELS: Record<BlockType, string> = {
  song: "Cântico",
  reading: "Leitura",
  text: "Texto",
  supper: "Ceia",
};

export const TEXT_BLOCK_LABELS = {
  /** Key for the text block in the admin panel */
  oracao: "Oração",
  pregacao: "Pregação",
  avisos: "Avisos",
  ofertorio: "Ofertório",
  encerramento: "Encerramento",
  kyrie: "Kyrie",
} as const;

const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

export function createBlock(type: BlockType, prefill = false): Block {
  switch (type) {
    case "song":
      return { id: uid(), type: "song", songId: null, isBlank: false, closed: prefill };
    case "reading":
      return { id: uid(), type: "reading", reference: "", closed: prefill };
    case "text":
      return { id: uid(), type: "text", subtitle: "", title: "", body: "", closed: prefill };
    case "supper":
      return { id: uid(), type: "supper", notes: "", closed: prefill };
  }
}

/** Blank starting state: title + no blocks. */
export function emptyForm(): FormState {
  return { title: "", program: [] };
}

export interface TextPreset {
  key: string;
  /** Button label in Portuguese. */
  label: string;
  subtitle?: string;
  title?: string;
  body?: string;
}

/** Fixed text slides with prefilled content (all render as `text` blocks). */
export const TEXT_PRESETS: TextPreset[] = [
  {
    key: "ofertorio",
    label: "Dízimos e ofertas",
    subtitle: "OFERTÓRIO",
    title: "Dízimos, Ofertas e nCesta da Partilha",
  },
  {
    key: "oracao-ofertorio",
    label: "Oração – Ofertório",
    subtitle: "CONSAGRAÇÃO",
    title: "Oração de ação de graças",
    body: "“Tudo vem de Ti Senhor,\ne do que é Teu, te damos”",
  },
  {
    key: "avisos",
    label: "Avisos",
    title: "Avisos e Saudações",
  },
  {
    key: "pai-nosso-bencao",
    label: "Pai Nosso e Bênção",
    title: "Pai Nosso e\nBênção Apostólica",
    body: "II Cor 13.13",
  },
  {
    key: "abraco-comunhao",
    label: "Abraço da Comunhão",
    title: "Abraço da Comunhão!",
  },
  {
    key: "oracao-infantil",
    label: "Oração – Infantil",
    subtitle: "EDIFICAÇÃO",
    title: "ORAÇÃO COM AS CRIANÇAS",
    body: "(até 9 anos)",
  },
  {
    key: "oracao-silenciosa-pastoral",
    label: "Oração – Silenciosa e Pastoral",
    title: "Oração silenciosa \ne Oração Pastoral",
  },
  {
    key: "pregacao",
    label: "Pregação",
    subtitle: "EDIFICAÇÃO",
    title: "Mensagem Bíblica",
  },
];

export function createTextPreset(key: string): Block {
  const preset = TEXT_PRESETS.find((p) => p.key === key);
  if (!preset) throw new Error(`Preset de texto desconhecido: ${key}`);
  return {
    id: uid(),
    type: "text",
    subtitle: preset.subtitle ?? "",
    title: preset.title ?? "",
    body: preset.body ?? "",
    closed: true,
  };
}

export interface BlockPreset {
  key: string;
  /** Button label in Portuguese. */
  label: string;
  /** Button tooltip in Portuguese. */
  hint: string;
  make: () => Block;
}

/** One-click prefilled blocks (text presets + supper), in button order. */
export const BLOCK_PRESETS: BlockPreset[] = [
  ...TEXT_PRESETS.map((p) => ({
    key: p.key,
    label: p.label,
    hint: `Texto: ${p.label}`,
    make: () => createTextPreset(p.key),
  })),
  {
    key: "ceia",
    label: "Ceia",
    hint: "Ceia: Celebração da Ceia",
    make: () => ({ id: uid(), type: "supper", notes: "Celebração da Ceia", closed: true }),
  },
  {
    key: "kyrie-cantico",
    label: "Kyrie (A3)",
    hint: "Cântico: Kyrie (A3)",
    make: () => ({ id: uid(), type: "song", songId: "A3", isBlank: false, closed: true }),
  },
];

export function createPreset(key: string): Block {
  const preset = BLOCK_PRESETS.find((p) => p.key === key);
  if (!preset) throw new Error(`Preset desconhecido: ${key}`);
  return preset.make();
}
