"""PDF → config.json extraction via Claude with tool-call loop.

The LLM is given the prompt template (without an embedded catalog) plus two
tools it can call as many times as it needs:

  search_songs(query)  — accent-insensitive search over titles, lyrics + codes
  search_texts(query)  — accent-insensitive search over text-block titles, body + codes

The backend executes each tool call against the local SQLite replica and feeds
the results back until Claude produces the final JSON (stop_reason == "end_turn").

Environment variable required:
  ANTHROPIC_API_KEY   — in backend/.env (loaded by api.py via firebase_rest.load_env)

Usage (direct CLI, mostly for testing):
  cd backend
  python pdf_extract.py path/to/culto.pdf
"""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Tool definitions sent to Claude
# ---------------------------------------------------------------------------

TOOLS: list[dict] = [
    {
        "name": "search_songs",
        "description": (
            "Search the registered song catalog by title or lyric content. "
            "Returns a list of matching songs, each with code, title, and full lyrics_text. "
            "Call this whenever you need to identify whether a song in the PDF exists in the catalog "
            "or to retrieve its canonical code. The search is accent-insensitive."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Search term: a song title, a lyric fragment, or a catalog code "
                        "(e.g. 'A3', 'gloria', 'santo'). Returns up to 10 results."
                    ),
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_texts",
        "description": (
            "Search the registered text-block presets by title, body content, or code. "
            "Returns matching text blocks with code, title, subtitle, and body. "
            "Call this to find canonical preset text blocks (prayers, announcements, etc.) "
            "that match content in the PDF."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Search term: a text block title, body fragment, or catalog code "
                        "(e.g. 'ofertório', 'pai nosso', 'AVISOS'). Returns up to 10 results."
                    ),
                }
            },
            "required": ["query"],
        },
    },
]

# Maximum tool-call rounds to avoid runaway loops
MAX_ROUNDS = 20

# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------


def _handle_search_songs(query: str) -> list[dict]:
    """Query the local SQLite song replica."""
    try:
        from songs_store import list_songs

        results = list_songs(query=query, limit=10)
        return [
            {
                "code": s.code,
                "title": s.title,
                "lyrics_text": s.lyrics_text,
            }
            for s in results
        ]
    except Exception as exc:  # noqa: BLE001
        return [{"error": str(exc)}]


def _handle_search_texts(query: str) -> list[dict]:
    """Query the local SQLite text replica."""
    try:
        from texts_store import list_texts

        results = list_texts(query=query, limit=10)
        return [
            {
                "code": t.code,
                "title": t.title,
                "subtitle": t.subtitle,
                "body": t.body,
            }
            for t in results
        ]
    except Exception as exc:  # noqa: BLE001
        return [{"error": str(exc)}]


def _dispatch_tool(name: str, tool_input: dict) -> str:
    """Execute a tool call and return the result as a JSON string."""
    if name == "search_songs":
        result = _handle_search_songs(str(tool_input.get("query", "")))
    elif name == "search_texts":
        result = _handle_search_texts(str(tool_input.get("query", "")))
    else:
        result = [{"error": f"Unknown tool: {name}"}]
    return json.dumps(result, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Prompt template (tool-aware variant — no catalog embedded)
# ---------------------------------------------------------------------------

def _build_system_prompt() -> str:
    """Return the system prompt for the tool-call session.

    Reuses the TypeScript template from pdfToConfigPrompt.ts but strips the
    static catalog sections — the LLM uses tools instead.
    """
    repo_root = Path(__file__).resolve().parent.parent
    template_path = repo_root / "frontend" / "src" / "lib" / "pdfToConfigPrompt.ts"
    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found: {template_path}")

    raw = template_path.read_text(encoding="utf-8")
    marker = "export default `"
    start = raw.find(marker)
    if start == -1:
        raise ValueError("Could not find template in pdfToConfigPrompt.ts")
    start += len(marker)
    end_marker = "`;"
    end = raw.rfind(end_marker, start)
    if end == -1:
        raise ValueError("Could not find closing backtick in pdfToConfigPrompt.ts")
    prompt = raw[start:end].replace("\\`", "`")

    # Replace static catalog placeholders with tool-use instructions
    tool_instructions = (
        "You have two tools available:\n"
        "- **search_songs(query)**: search the registered song catalog by title, lyric fragment, or code.\n"
        "- **search_texts(query)**: search registered text-block presets by title, body fragment, or code.\n\n"
        "Use these tools to look up songs and texts as you read the PDF. "
        "Do not guess catalog codes — always search to confirm a match. "
        "If no match is found after searching, treat the song as custom (songId: null)."
    )

    prompt = (
        prompt
        .replace(
            # Remove the full static registered-songs section
            "<REGISTERED_SONGS>\n<SONG_LIST_PLACEHOLDER>\n</REGISTERED_SONGS>",
            "<REGISTERED_SONGS>\n(Use the search_songs tool to look up songs by title, lyrics, or code.)\n</REGISTERED_SONGS>",
        )
        .replace("<SONG_LIST_PLACEHOLDER>", "(Use the search_songs tool to look up songs.)")
        .replace(
            "```\n<CATALOG_JSON_PLACEHOLDER>\n```",
            tool_instructions,
        )
        .replace("<CATALOG_JSON_PLACEHOLDER>", tool_instructions)
        # PDF is attached as a file, not extracted text
        .replace(
            "<PDF_TEXT_PLACEHOLDER>",
            "The PDF is attached to this message. Read it directly.",
        )
    )
    return prompt


# ---------------------------------------------------------------------------
# Main extraction function
# ---------------------------------------------------------------------------


def extract_config_from_pdf(pdf_bytes: bytes) -> str:
    """Run the full tool-call loop and return the final config JSON string.

    Args:
        pdf_bytes: raw bytes of the uploaded PDF.

    Returns:
        The JSON string produced by Claude (the canonical config.json content).

    Raises:
        RuntimeError: on API errors or if Claude never produces a final answer.
        ImportError: if the `anthropic` package is not installed.
    """
    try:
        import anthropic
    except ImportError as exc:
        raise ImportError(
            "Package 'anthropic' not installed. Run: pip install anthropic"
        ) from exc

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY not set. Add it to backend/.env."
        )

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = _build_system_prompt()

    pdf_b64 = base64.standard_b64encode(pdf_bytes).decode("ascii")

    # Initial user message: attach the PDF as a base64 document
    messages: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": pdf_b64,
                    },
                },
                {
                    "type": "text",
                    "text": (
                        "Read the attached PDF and produce the canonical config.json "
                        "following the system instructions. Use the search tools to look up "
                        "songs and text blocks. Output only the raw JSON."
                    ),
                },
            ],
        }
    ]

    for round_num in range(MAX_ROUNDS):
        response = client.messages.create(
            model="claude-haiku-5-5",
            max_tokens=4096,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )

        # Append assistant turn to the conversation
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # Extract the text content block containing the JSON
            for block in response.content:
                if hasattr(block, "type") and block.type == "text":
                    raw_text = block.text.strip()
                    try:
                        return _extract_json(raw_text)
                    except ValueError as exc:
                        # Haiku produced something unparseable — hand off to the
                        # repair agent (one Sonnet call) before giving up.
                        return _repair_json(raw_text, str(exc), client)
            raise RuntimeError("Claude returned end_turn but no text block found.")

        if response.stop_reason == "tool_use":
            # Execute all tool calls in this turn and collect results
            tool_results: list[dict] = []
            for block in response.content:
                if not (hasattr(block, "type") and block.type == "tool_use"):
                    continue
                result_json = _dispatch_tool(block.name, block.input)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_json,
                    }
                )
            if tool_results:
                messages.append({"role": "user", "content": tool_results})
            continue

        # Unexpected stop reason (max_tokens, stop_sequence, etc.)
        raise RuntimeError(
            f"Unexpected stop_reason '{response.stop_reason}' on round {round_num + 1}."
        )

    raise RuntimeError(f"Tool-call loop exceeded {MAX_ROUNDS} rounds without a final answer.")


def _extract_json(text: str) -> str:
    """Extract the first top-level JSON object from text.

    Handles three cases:
    - Clean JSON (model followed instructions)
    - JSON wrapped in markdown code fences (```json ... ``` or ``` ... ```)
    - JSON preceded/followed by prose (Haiku sometimes adds an intro sentence)
    """
    text = text.strip()

    # Strip code fences first if present
    if text.startswith("```"):
        text = text[text.find("\n") + 1:]
        if text.endswith("```"):
            text = text[: text.rfind("```")].rstrip()
        text = text.strip()

    # If it already starts with '{', trust it
    if text.startswith("{"):
        return text

    # Find the first '{' and the matching closing '}' via brace counting
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in model response.")

    depth = 0
    in_string = False
    escape_next = False
    for i, ch in enumerate(text[start:], start):
        if escape_next:
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    raise ValueError("Unbalanced braces in model response — could not extract JSON.")


def _repair_json(broken_text: str, error: str, client: "anthropic.Anthropic") -> str:
    """Ask a more capable model to fix a broken JSON response.

    Only called when _extract_json fails on the Haiku output. Uses
    claude-sonnet-4-5 for a single, cheap repair call with no tools and no PDF.
    """
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": (
                    "The following text was supposed to be a canonical ICPC config.json "
                    "but could not be parsed. Fix it and return ONLY the valid JSON object, "
                    "with no prose, no markdown fences, no extra keys.\n\n"
                    f"Parse error: {error}\n\n"
                    f"Broken output:\n{broken_text}"
                ),
            }
        ],
    )
    for block in response.content:
        if hasattr(block, "type") and block.type == "text":
            return _extract_json(block.text.strip())
    raise RuntimeError("Repair agent returned no text block.")


# ---------------------------------------------------------------------------
# CLI entry point (for local testing)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python pdf_extract.py <path/to/culto.pdf>", file=sys.stderr)
        sys.exit(1)

    pdf_path = Path(sys.argv[1])
    if not pdf_path.is_file():
        print(f"File not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    # Load .env from backend/ so ANTHROPIC_API_KEY is available
    env_path = Path(__file__).parent / ".env"
    if env_path.is_file():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())

    result = extract_config_from_pdf(pdf_path.read_bytes())
    print(result)
