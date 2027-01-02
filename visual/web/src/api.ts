export type FieldKind = "file" | "folder" | "choice" | "text" | "flag";

export interface ActionField {
  name: string;
  label: string;
  kind: FieldKind;
  required: boolean;
  help: string;
  choices: string[] | null;
}

export interface ActionDef {
  id: string;
  title: string;
  help: string;
  fields: ActionField[];
}

export type FieldValues = Record<string, string | boolean>;

export interface RunResult {
  ok: boolean;
  exitCode: number | null;
  output: string;
  error?: string;
}

export async function fetchActions(): Promise<ActionDef[]> {
  const response = await fetch("/api/actions");
  if (!response.ok) {
    throw new Error(`Could not load actions (${response.status}).`);
  }
  return (await response.json()) as ActionDef[];
}

export async function runAction(
  action: string,
  values: FieldValues,
): Promise<RunResult> {
  const response = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, values }),
  });

  const body = (await response.json().catch(() => null)) as
    | (RunResult & { error?: string })
    | null;

  if (!response.ok) {
    return {
      ok: false,
      exitCode: null,
      output: "",
      error: body?.error || `Request failed (${response.status}).`,
    };
  }

  return body ?? { ok: false, exitCode: null, output: "", error: "Empty response." };
}
