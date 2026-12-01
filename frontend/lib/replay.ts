/**
 * Replay of a case recorded from the real API (see scripts/record_replay.py). It needs no server and makes no
 * model calls, so the demo never stalls on a free-tier limit or a cold start. Every figure it shows comes from the
 * recorded pipeline run; this file only decides which recorded stage to show and remembers the reviewer's clicks.
 */
import type { CaseView, ReviewItem, VerifyResult } from "./types";

type Stage = { view: CaseView; answers: { id: string; answer: string; payload: unknown }[] };
type Recording = { case_id: string; stages: Stage[] };
type State = { stage: number; answers: Record<string, { answer: string; payload: unknown }> };

export const isReplayId = (id: string) => id.startsWith("replay-");
const nameOf = (id: string) => id.slice("replay-".length).split("~")[0];
const base = (id: string) => `/replay/${nameOf(id)}`;

const cache = new Map<string, Promise<Recording>>();
function load(id: string): Promise<Recording> {
  const name = nameOf(id);
  if (!cache.has(name)) {
    cache.set(name, fetch(`/replay/${name}/stages.json`).then((r) => {
      if (!r.ok) throw new Error(`No recorded case called ${name}.`);
      return r.json();
    }));
  }
  return cache.get(name)!;
}

const memory = new Map<string, State>();
function readState(id: string): State {
  try {
    const raw = sessionStorage.getItem(`munshi:${id}`);
    if (raw) return JSON.parse(raw);
  } catch { /* storage blocked: fall back to memory */ }
  return memory.get(id) ?? { stage: 0, answers: {} };
}
function writeState(id: string, s: State) {
  memory.set(id, s);
  try { sessionStorage.setItem(`munshi:${id}`, JSON.stringify(s)); } catch { /* ignore */ }
}

function render(id: string, rec: Recording, s: State): CaseView {
  const v: CaseView = JSON.parse(JSON.stringify(rec.stages[Math.min(s.stage, rec.stages.length - 1)].view));
  v.case_id = id;
  v.review = v.review.map((i: ReviewItem) => {
    const a = s.answers[i.id];
    return a && i.status === "open" ? { ...i, status: "resolved", answer: a.answer, answered_by: "reviewer", payload: (a.payload as ReviewItem["payload"]) ?? i.payload } : i;
  });
  return v;
}

export const replay = {
  /** A fresh run of a recording; the suffix keeps two runs of the same recording apart. */
  newId(name: string) {
    return `replay-${name}~${Math.random().toString(36).slice(2, 7)}`;
  },
  async get(id: string): Promise<CaseView> {
    return render(id, await load(id), readState(id));
  },
  /** The answer the recorded reviewer gave, so the console can offer "fill from the answer key" on samples. */
  async recordedAnswer(id: string, itemId: string) {
    const rec = await load(id);
    for (const st of rec.stages) {
      const a = st.answers.find((x) => x.id === itemId);
      if (a) return a;
    }
    return null;
  },
  async answer(id: string, itemId: string, answer: string, payload?: unknown): Promise<CaseView & { notice?: string }> {
    const rec = await load(id);
    const s = readState(id);
    const view = render(id, rec, s);
    const item = view.review.find((i) => i.id === itemId);
    if (!item) throw new Error("no such review item");
    if (!item.options.some((o) => o.key === answer)) throw new Error(`${answer} is not an option for this item`);
    if (item.type === "unreadable_document" && answer === "manual" && !payload) throw new Error("manual entry needs the invoice fields");
    s.answers[itemId] = { answer, payload: payload ?? null };

    const recorded = rec.stages[s.stage].answers.find((a) => a.id === itemId);
    let notice: string | undefined;
    if (recorded && recorded.answer !== answer) {
      const label = item.options.find((o) => o.key === recorded.answer)?.label ?? recorded.answer;
      notice = `This is a recorded run, so the figures follow the recorded answer ("${label}"). Run the live API to see your choice change the return.`;
    }
    // Move to the next recorded stage once every blocking item of this one has an answer.
    const stillOpen = render(id, rec, s).review.filter((i) => i.status === "open" && i.blocking);
    if (stillOpen.length === 0 && s.stage < rec.stages.length - 1) s.stage += 1;
    writeState(id, s);
    return { ...render(id, rec, s), notice };
  },
  async verify(id: string): Promise<VerifyResult> {
    const r = await fetch(`${base(id)}/verify.json`);
    return r.json();
  },
  inputUrl: (id: string, path: string) => `${base(id)}/inputs/${path}`,
  fileUrl: (id: string, name: string) => `${base(id)}/files/${name}`,
};
