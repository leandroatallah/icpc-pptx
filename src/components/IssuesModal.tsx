import { useEffect } from "react";
import type { Issue } from "../lib/validation";

export default function IssuesModal({
  issues,
  onClose,
}: {
  issues: Issue[];
  onClose: () => void;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Pendências"
    >
      <div
        className="max-h-[80vh] w-full max-w-lg overflow-auto rounded-lg bg-white p-4 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center">
          <h2 className="font-semibold">
            Pendências ({issues.length})
          </h2>
          <button
            type="button"
            onClick={onClose}
            title="Fechar"
            className="ml-auto rounded-md px-2 py-1 text-sm text-stone-500 hover:bg-stone-100"
          >
            ✕
          </button>
        </div>
        {issues.length === 0 ? (
          <p className="text-sm text-green-700">✓ Nenhuma pendência. Pronto para gerar.</p>
        ) : (
          <ul className="space-y-2">
            {issues.map((issue, i) => (
              <li
                key={`${issue.key}-${i}`}
                className="flex gap-2 rounded-md border border-red-200 bg-red-50 p-2 text-sm"
              >
                <span className="shrink-0 rounded bg-white px-1.5 py-0.5 text-xs font-medium text-red-800 ring-1 ring-red-200">
                  {issue.label}
                </span>
                <span className="text-red-900">{issue.message}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
