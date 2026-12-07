# Textos: prefill text blocks

## Overview
System for managing prefill text slide blocks, similar to the existing songs
management. Text blocks live in Firestore, replicate to SQLite, and are edited
through the "Textos" view.

Related code: `backend/texts_store.py`, `backend/seed_texts.py`, `backend/api.py`
(`GET/PUT /api/texts`), `frontend/src/lib/texts.ts`,
`frontend/src/components/TextAdmin.tsx`.

## Quick Start

### 1. Start the Backend
```bash
cd backend
source .venv/bin/activate
python3 seed_texts.py  # Initialize text database
uvicorn api:app --port 8000
```

### 2. Start the Frontend
```bash
cd frontend
pnpm dev
```

### 3. Use the Text Admin

1. Open http://localhost:5173 in your browser
2. Click the view switcher in the header: "Montar culto" → "Cânticos" → "Textos"
3. You'll see the TextAdmin panel with:
   - Search box to find texts
   - List of available texts
   - Edit form (when a text is selected)

### 4. Create/Edit a Text Block

1. Click on an existing text (e.g., "Oração de Adoração")
2. The form will load with the text content
3. Edit title, subtitle, or body as needed
4. Click "Salvar texto" to save
5. Use "Sincronizar" to sync with Firestore (when online)

## Example Text Blocks

The system comes with 8 pre-configured text blocks:

| Code | Title | Purpose |
|------|-------|---------|
| ORAÇÃO | Oração de Adoração | Opening prayer |
| ORACAO-OFERTORIO | Oração do Ofertório | Offering prayer |
| AVISOS | Avisos e Saudações | Announcements |
| PAI-NOSSO | Pai Nosso e Bênção | Lord's Prayer & blessing |
| ABRACCO | Abraço da Comunhão | Fellowship blessing |
| KYRIE | Kyrie Eleison | Kyrie prayer |
| MENSAGEM | Mensagem Bíblica | Sermon intro |
| ENCERRAMENTO | Encerramento | Closing |

## API Usage

### List All Texts
```bash
curl http://localhost:8000/api/texts
```

### Search Texts
```bash
curl "http://localhost:8000/api/texts?q=oracao"
```

### Get Specific Text
```bash
curl http://localhost:8000/api/texts/ORAÇÃO
```

### Create/Update Text (requires auth)
```bash
curl -X PUT http://localhost:8000/api/texts/NOVO \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "title": "Novo Texto",
    "subtitle": "SUBTÍTULO",
    "body": "Conteúdo do texto.\n\nSegundo parágrafo."
  }'
```

## Data Model

Source of truth (`data/texts.json`, `data/texts.db`, Firestore `texts/{CODE}`):

```typescript
interface TextContent {
  code: string;      // Code (e.g., "ORAÇÃO", "ORACAO-OFERTORIO")
  title: string;     // Display title
  subtitle?: string; // Optional subtitle
  body: string;      // Main content (paragraphs separated by blank lines)
  updated_at: string; // ISO timestamp
}
```

`GET /api/texts/{code}` returns the same shape but exposes the code as `id`
(`frontend/src/lib/texts.ts` consumes `id`).

## Storage Architecture

- **Firestore**: `texts/{CODE}` documents (cloud truth)
- **SQLite**: `data/texts.db` (local replica for offline)
- **JSON Backup**: `data/texts.json` (git-tracked export)

Sync flow:
1. App saves to SQLite locally
2. If online: push to Firestore immediately
3. If offline: queue write, push on next sync
4. Sync pulls Firestore → SQLite + flushes queue

## Search Features

Accent-insensitive search using Unicode folding:
- "oracao" matches "ORAÇÃO", "ORACAO-OFERTORIO"
- "Kyrie" matches "KYRIE"
- "aviso" matches "AVISOS", "ENCERRAMENTO" (body contains "avisos")
- Codes are searchable too: "bencao" matches code "BÊNÇÃO" (partial codes also work)

## Integration Points

### Using Texts in PPTX Generation

Current state: Text blocks are managed separately. To use them in PPTX:

1. Copy text content from TextAdmin
2. Paste into a text block in the program editor
3. Or extend the editor to insert from catalog (future enhancement)

### Future Enhancements

- Direct insertion from catalog into program editor
- Preset management linked to stored texts
- Bulk import/export
- Version history
- Translation support

## Troubleshooting

### "Falha ao carregar catálogo offline"
- Check that `data/texts.json` exists and is valid JSON
- Verify backend can read the file

### "Falha ao salvar (401)"
- Firebase not configured or session expired
- Click "Sair" and log in again

### "Firestore inacessível (offline?)"
- No Firebase credentials configured
- Works in offline mode (SQLite only)
- Set FIRESTORE_EMULATOR_HOST for local dev

### No texts appearing
- Run `python3 backend/seed_texts.py` to initialize
- Check `data/texts.db` was created
- Restart backend to reload
