import { useState } from "react";
import { copyText, downloadFile } from "../lib/download";

export default function JsonPreview({
  newJson,
  legacyJson,
  onClose,
}: {
  newJson: string;
  legacyJson: string;
  onClose?: () => void;
}) {
  const [tab, setTab] = useState<"new" | "legacy">("new");
  const [copied, setCopied] = useState(false);
  const active = tab === "new" ? newJson : legacyJson;

  const copy = async () => {
    await copyText(active);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const download = () => downloadFile("config.json", active);

  return (
    <div className="overflow-hidden rounded-lg border border-stone-300 bg-white shadow-sm">
      <div className="flex items-center gap-2 border-b border-stone-200 p-2">
        <div className="flex rounded-md bg-olive-100 p-0.5 text-sm">
          <button
            type="button"
            className={`rounded px-3 py-1 ${tab === "new" ? "bg-white font-medium text-olive-900 shadow" : "text-stone-500"}`}
            onClick={() => setTab("new")}
          >
            Novo
          </button>
          <button
            type="button"
            className={`rounded px-3 py-1 ${tab === "legacy" ? "bg-white font-medium text-olive-900 shadow" : "text-stone-500"}`}
            onClick={() => setTab("legacy")}
          >
            Legado
          </button>
        </div>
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
        {active}
      </pre>
    </div>
  );
}
