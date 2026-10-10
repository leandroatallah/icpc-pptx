import type { Block, FormState } from "./types";

const uid = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

function song(songId: number, isKids = false): Block {
  return { id: uid(), type: "song", songId, isKids, isBlank: false };
}

function text(body: string, title?: string, subtitle?: string): Block {
  return {
    id: uid(),
    type: "text",
    body,
    ...(title ? { title } : {}),
    ...(subtitle ? { subtitle } : {}),
  };
}

/** Initial state mirroring the week-18 PPTX order (layout reference only). */
export function week18Example(): FormState {
  return {
    title: "18º Domingo após o Pentecoste",
    program: [
      song(23),
      { id: uid(), type: "reading", reference: "Rm 8:28-30" },
      song(12),
      text("Oração de Adoração", "Oração"),
      { id: uid(), type: "reading", reference: "Gen 2:25-3:2" },
      text("Kyrie + oração silenciosa e pastoral", "Kyrie"),
      song(30),
      song(45),
      song(51),
      { id: uid(), type: "text", title: "ORAÇÃO COM AS CRIANÇAS", subtitle: "até 9 anos", body: "" },
      song(3, true),
      song(5, true),
      text("Mensagem bíblica", "Mensagem"),
      song(25),
      { id: uid(), type: "supper", notes: "Celebração da Ceia" },
      text("Ofertório", "Ofertório"),
      song(13),
      text("Consagração, avisos, Pai Nosso, Credo Apostólico, abraço da comunhão.", "Encerramento"),
    ],
  };
}
