import { useState } from "react";
import { copyText, downloadFile } from "../lib/download";

export default function JsonPreview({
  json,
  onClose,
}: {
  json: string;
  onClose?: () => void;
}) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    await copyText(json);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const download = () => downloadFile("config.json", json);

  return (
    <div className="overflow-hidden rounded-lg border border-stone-300 bg-white shadow-sm">
      <div className="flex items-center gap-2 border-b border-stone-200 p-2">
        <span className="ml-auto flex gap-2">
          <button
            type="button"
            onClick={copy}
            className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-olive-100"
          >
            {copied ? "Copiado!" : "Copiar JSON"}
          </button>
          <button
            type="button"
            onClick={download}
            className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800"
          >
            Baixar config.json
          </button>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              title="Fechar"
              className="rounded-md px-2 py-1 text-sm text-stone-500 hover:bg-stone-100"
            >
              ✕
            </button>
          )}
        </span>
      </div>
      <pre className="max-h-[70vh] overflow-auto bg-stone-950 p-4 text-left text-xs leading-relaxed text-stone-100">
        {json}
      </pre>
    </div>
  );
}
