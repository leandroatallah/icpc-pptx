/**
 * Prompt template for PDF → canonical config.json extraction.
 *
 * Placeholders filled at runtime by buildPdfToConfigPrompt() and the CLI:
 *   <PDF_TEXT_PLACEHOLDER>        – PDF input instructions in the CLI, extracted text in the UI
 *   <SONG_LIST_PLACEHOLDER>       – short code→title catalog summary
 *   <CATALOG_JSON_PLACEHOLDER>    – full catalog JSON (code, title, lyrics_text)
 */

export default `# Prompt: Extract Reunião PDF → ICPC config.json

Use the following instructions to convert a PDF of a church reunion service into a canonical ICPC JSON configuration file.

---

## INPUT

You will receive:
1. A reunion PDF as an attachment. Read it to identify the **reunião (reunion) service order** and the lyrics of every song. PDF layouts and section orders can vary; infer the structure from the content instead of assuming a fixed pattern.
2. A **registered songs catalog** — the complete list of songs known to the system (see below).

### PDF source or extracted text

<PDF_TEXT_PLACEHOLDER>

Read the attached PDF directly (and any extracted text provided with it) to identify the service structure, all content blocks, and each song's lyrics. No separate extracted-text file is required when the PDF is attached.

Your job is to produce one JSON file: a canonical \`config.json\` for the ICPC PPTX generator.

---

## OUTPUT FORMAT — canonical \`config.json\`

Produce **exactly** this shape. Do not add extra top-level keys, do not add a \`week\` field, do not add a \`supper\` boolean, do not add \`music\`, \`child_music\`, or \`read\` keys.

\`\`\`json
{
  "files": {
    "template": "data/ICPC_Culto_Dominical_Template.pptx"
  },
  "data": {
    "title": "<TÍTULO DO CULTO>",
    "program": [
      <block>,
      <block>
    ]
  }
}
\`\`\`

- The \`files\` object is a **hidden constant**. The form edits only \`data\`. Always emit the \`files\` above verbatim.
- The output filename is derived from the title slug and is not part of the JSON. (Example: title \`"18º Domingo após o Pentecoste"\` → \`ICPC_18º_Domingo_após_o_Pentecoste.pptx\`. You do not need to emit the filename.)
- \`program\` is an **ordered list** of blocks, in the exact order they appear in the service. The PPTX engine renders them in that order.

---

## BLOCK TYPES (V1 only)

Only these four block types exist:

| Type      | Portuguese label | When to use                                                        |
|-----------|------------------|--------------------------------------------------------------------|
| \`song\`    | Cântico          | Any song from the catalog OR any song whose lyrics appear in the PDF |
| \`reading\` | Leitura          | A Bible reading / Scripture passage, referenced by its short title |
| \`text\`    | Texto            | Any other text slide (opening prayer, announcements, sermon title, closing, offering, benediction, Kyrie as text, etc.) |
| \`supper\`  | Ceia             | The Lord's Supper / Holy Communion celebration                     |

Do **not** emit block types \`image\`, \`video\`, or \`header\`.

---

## BLOCK SCHEMAS

### Song block — catalog song

Use when the PDF song **matches** a registered song (by lyrics or explicit code/title mention):

\`\`\`json
{
  "type": "song",
  "songId": "<CODE>"
}
\`\`\`

- \`songId\` is the **catalog code** (e.g. \`"A1"\`, \`"C3"\`, \`"CPC001"\`), as a string. Match case-insensitively, but emit the code in canonical uppercase (e.g. \`"A1"\`, not \`"a1"\`).
- Do not add \`customTitle\`, \`paragraphs\`, or UI-only fields to a catalog song. The engine fills lyrics from the database at render time.

### Song block — CUSTOM / unknown song (lyrics given in the PDF but NOT in the catalog)

Use when the PDF contains a song's lyrics but the song is **not** in the registered catalog. Transcribe only the lyrics needed for this church reunion's non-commercial service config. Do not use or present them for sale, advertising, monetized distribution, or any other commercial purpose. A non-commercial purpose does not itself establish copyright permission; do not make legal claims in the JSON.

\`\`\`json
{
  "type": "song",
  "songId": null,
  "customTitle": "<Título do cântico, em português>",
  "paragraphs": [
    "<1ª estrofe / parágrafo, exatamente como no PDF>",
    "<2º parágrafo>",
    "<...>"
  ]
}
\`\`\`

- \`songId\` must be \`null\`.
- \`customTitle\` is the song title as it appears in the PDF, in Portuguese. If the PDF gives no title, use a descriptive title like the first line or \`"Cântico sem título"\`.
- \`paragraphs\` is a list of strings, one per lyric paragraph/stanza as separated in the PDF. Split on blank lines. Keep the original Portuguese wording and line breaks **within** each paragraph (use \`\\n\` inside a paragraph only if the PDF keeps a single stanza on multiple lines that should stay together).
- Do not add an \`isBlank\` field; the importer recognizes a custom song from \`songId: null\`.

**Important rules for custom songs:**
- Do **not** invent a catalog code for an unknown song. Do not pick the closest-looking code. If the song is not in the catalog, it is a blank/custom song.
- Do **not** try to match an unknown song to a catalog entry just because titles are similar. Match only when the lyrics clearly correspond to a registered song.
- Custom songs are **not** added to the songs database. They live only in the \`config.json\` as custom song blocks. The JSON importer already supports this format: \`songId: null\`, \`customTitle\`, and \`paragraphs\`.

### Reading block

\`\`\`json
{
  "type": "reading",
  "reference": "<ex. Rm 8:28-30>"
}
\`\`\`

- \`reference\` is a **short title**, kept verbatim as the PDF writes it (e.g. \`Rm 8:28-30\`, \`Salmo 23:1-6\`). Do not expand or normalize abbreviated book names, and do not add the verse text: the slide renders only this reference.

### Text block

\`\`\`json
{
  "type": "text",
  "subtitle": "<subtítulo, ex. EDIFICAÇÃO ou string vazia>",
  "title": "<título do texto>",
  "body": "<corpo do texto>"
}
\`\`\`

- \`subtitle\`, \`title\`, and \`body\` are strings. Any of them may be empty, but the block must carry something — do not emit an entirely empty text block.
- For blocks that correspond to known text presets in the UI (e.g. "Oração", "Avisos", "Pregação", "Ofertório", "Encerramento", "Kyrie", "Abraço da Comunhão", "Pai Nosso e Bênção"), prefer the canonical wording already used by the system when the PDF matches it:
  - **Ofertório / Dízimos e ofertas**: \`subtitle: "OFERTÓRIO"\`, \`title: "Dízimos, Ofertas e Cesta da Partilha"\`.
  - **Oração do Ofertório**: \`subtitle: "CONSAGRAÇÃO"\`, \`title: "Oração de ação de graças"\`, \`body: "Tudo vem de Ti Senhor, e do que é Teu, te damos"\`.
  - **Pai Nosso e Bênção**: \`title: "Pai Nosso e\\nBênção Apostólica"\`, \`body: "II Cor 13.13"\`.
  - **Abraço da Comunhão**: \`title: "Abraço da Comunhão!"\`.
  - **Avisos**: \`title: "Avisos e Saudações"\`.
  - **Pregação / Mensagem Bíblica**: \`subtitle: "EDIFICAÇÃO"\`, \`title: "Mensagem Bíblica"\` (or the sermon title if the PDF gives a specific one).
  - **Encerramento**: \`title: "Encerramento"\`, \`body: "Consagração, avisos, Pai Nosso, Credo Apostólico, abraço da comunhão."\` (only if the PDF closing really is that standard sequence).
  - **Kyrie** when used as a text slide (not as the song A3): render as a \`text\` block with \`title: "Kyrie Eleison"\` and the traditional text as \`body\`. (If the PDF presents Kyrie as a song/canticle, use the song block with \`songId: "A3"\` instead.)
- Otherwise, use the wording from the PDF directly for \`title\` and \`body\`.

### Supper block

\`\`\`json
{
  "type": "supper",
  "notes": "Celebração da Ceia"
}
\`\`\`

- Use when the PDF contains the Lord's Supper / Holy Communion. \`notes\` is optional; use \`"Celebração da Ceia"\` unless the PDF gives a more specific note.

---

## SONG MATCHING RULES

Any lyrics copied into the resulting JSON are only for this non-commercial church reunion/service config, not for sale, advertising, or monetized distribution. Do not add copyright commentary to the JSON; do not claim that non-commercial use automatically grants permission.

You have the complete registered catalog (codes + titles + lyrics) below. Use it to decide, for each song in the PDF, whether to emit a catalog song block (\`songId\` = code) or a custom song block (\`songId: null\` + \`customTitle\` + \`paragraphs\`).

1. If the PDF **explicitly states the song code** (e.g. "A15", "C3" or "CPC001"), emit a catalog song block with that \`songId\`. Still double-check that the code exists in the catalog; if the stated code is not present, treat the song as custom.
2. If the PDF does not state a code but the **lyrics match** a registered song, emit a catalog song block with that song's code.
3. If the lyrics do **not** match any registered song, emit a **custom song block** with \`songId: null\`, \`customTitle\`, and \`paragraphs\`. Use the title given in the PDF when available.
4. When in doubt between "similar but not identical" lyrics and a catalog song, treat it as **custom** unless you are confident the lyrics are the same song. It is better to carry the lyrics inline than to mislabel a song.
5. A song may appear more than once in the same program. If the same catalog song is used twice, emit it twice (two separate blocks with the same \`songId\`). The UI will later warn about duplicates; do not deduplicate them yourself.

---

## REGISTERED SONGS CATALOG

The following is the **complete** list of songs known to the system. Use it for matching. Each entry shows \`code\`, \`title\`, and \`lyrics_text\`.

<REGISTERED_SONGS>
<SONG_LIST_PLACEHOLDER>
</REGISTERED_SONGS>

---

## STEP-BY-STEP PROCESS

1. Read the supplied PDF and identify the service structure in order: opening, songs, readings, texts, supper, closing, etc. Its format may vary, so infer the structure from its content.
2. For each item, decide the block type.
3. For each song item:
   a. Try to identify the song by code or by lyrics against the catalog.
   b. If matched → emit a catalog \`song\` block with \`songId\` = code.
   c. If not matched → emit a custom \`song\` block with \`songId: null\`, the PDF title as \`customTitle\`, and the PDF lyrics split into \`paragraphs\`.
4. For each reading → emit a \`reading\` block whose \`reference\` is the short title exactly as the PDF writes it (e.g. \`Rm 8:28-30\`); do not expand book names and do not include verse text.
5. For each text slide → emit a \`text\` block. Prefer the canonical preset wording when the PDF matches a known preset; otherwise use the PDF wording.
6. For the supper → emit a \`supper\` block.
7. Assemble the \`program\` array in exact service order.
8. Choose a clear title for the service (\`data.title\`) based on the PDF (e.g. the reunion name / theme / date).
9. Wrap everything into the canonical \`config.json\` shape with the fixed \`files\` object.
10. Output **only** the JSON. Do not add markdown around it (no \`\`\`json wrappers); output the raw JSON text. If you must use markdown code fences, use plain fences with no language tag and no extra commentary before or after.

---

## EDGE CASES

- If the PDF mentions a song only by title and the title is ambiguous, look at the lyrics that follow. Match by lyrics, not by title alone, because titles can be reused or translated.
- If a song has no lyrics in the PDF (title only), still emit it as a custom song block with \`songId: null\`, \`customTitle\`, and \`paragraphs: [""]\` (one empty paragraph) so the block is valid; the user can fill lyrics later in the UI.
- If the PDF contains a child song (C* codes) for an adult service or vice-versa, still match by lyrics/code as usual; the \`is_child\` flag is a catalog attribute only and does not affect block emission.
- Do not emit empty \`program\` arrays. A valid program has at least one block.
- Do not omit blocks that seem "minor" (short announcements, a brief prayer). The service order is the source of truth.

---

# REGISTERED SONGS CATALOG (complete, for matching)

The catalog below is the authoritative list. Each song has a \`code\`, \`title\`, and full \`lyrics_text\`. Match PDF songs against these lyrics.

\`\`\`
<CATALOG_JSON_PLACEHOLDER>
\`\`\`

---

# END OF PROMPT
`;
