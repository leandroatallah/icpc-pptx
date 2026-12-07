import { useState } from "react";
import Drawer from "./Drawer";
import { inputCls } from "./adminStyles";

export interface TextFormValues {
  code: string;
  title: string;
  subtitle: string;
  body: string;
}

interface Props {
  mode: "create" | "edit";
  initial: TextFormValues;
  saving: boolean;
  /** Desabilita campos (ex. sincronizando). */
  disabled: boolean;
  error: string | null;
  onSubmit: (values: TextFormValues) => void;
  onClose: () => void;
}

const FORM_ID = "text-form";

export default function TextFormDrawer({
  mode,
  initial,
  saving,
  disabled,
  error,
  onSubmit,
  onClose,
}: Props) {
  const [code, setCode] = useState(initial.code);
  const [title, setTitle] = useState(initial.title);
  const [subtitle, setSubtitle] = useState(initial.subtitle);
  const [body, setBody] = useState(initial.body);

  const locked = saving || disabled;
  const editing = mode === "edit";

  return (
    <Drawer
      open
      title={editing ? "Editar texto" : "Novo texto"}
      busy={saving}
      onClose={onClose}
      footer={
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={saving}
            className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100 disabled:opacity-40"
            onClick={onClose}
          >
            Cancelar
          </button>
          <button
            type="submit"
            form={FORM_ID}
            disabled={locked}
            className="ml-auto rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-60"
          >
            {saving ? "Salvando…" : editing ? "Salvar texto" : "Criar texto"}
          </button>
        </div>
      }
    >
      <form
        id={FORM_ID}
        className="space-y-2"
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit({ code, title, subtitle, body });
        }}
      >
        {error && (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 p-2 text-sm text-red-800">
            {error}
          </p>
        )}
        <div className="grid gap-2 sm:grid-cols-[8rem_1fr]">
          <input
            className={inputCls}
            placeholder="Código (ex. ORAÇÃO)"
            value={code}
            readOnly={editing}
            disabled={locked}
            title={editing ? "Código fixo na edição" : undefined}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
          />
          <input
            className={inputCls}
            placeholder="Título"
            value={title}
            disabled={locked}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>
        <input
          className={inputCls}
          placeholder="Subtítulo (opcional)"
          value={subtitle}
          disabled={locked}
          onChange={(e) => setSubtitle(e.target.value)}
        />
        <textarea
          className={`${inputCls} min-h-64`}
          placeholder={"Parágrafo 1\n\nParágrafo 2\n\nObservações"}
          value={body}
          disabled={locked}
          onChange={(e) => setBody(e.target.value)}
        />
      </form>
    </Drawer>
  );
}
