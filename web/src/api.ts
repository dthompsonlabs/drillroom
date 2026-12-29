import { call, send } from "./http";

export type Pace = "full" | "short" | "extra" | "untimed";
export type GoalState = "met" | "late" | "missed" | "broken" | "credited";
export type Count = Record<GoalState, number>;
export interface Named { id: string; name: string; about: string }
export interface Reference { title: string; url: string }
export interface Scenario {
  id: string; title: string; company: string; minutes: number; summary: string; practices: string[]; roles: Named[]; events: number; goals: number;
  briefing: string; references: Reference[]; built_in: boolean;
}
export interface Happening { id: string; at: number; kind: "call" | "report" | "email" | "screen"; from: string; title: string; text: string }
export interface Decision { id: string; at: number; who: string; words: string; note: string }
export interface Message { id: string; at: number; name: string; question: string; reply: string; origin: "ai" | "prepared" | "replaced"; model: string }
export interface Action { id: string; label: string; targets: string[] }
export interface Exercise {
  id: string; team: string; pace: Pace; place: string | null; model: string; elapsed: number; state: "paused" | "running" | "finished"; example: number; scenario_id: string;
  title: string; company: string; minutes: number; briefing: string; over: boolean; roles: Named[]; targets: Record<string, string>; actions: Action[];
  characters: { id: string; name: string; role: string; asks: string[] }[]; events: Happening[]; decisions: Decision[]; messages: Message[];
}
export interface Row {
  id: string; team: string; state: Exercise["state"]; elapsed: number; pace: Pace; example: number; created_at: string; finished_at: string | null; scenario_id: string;
  title: string; minutes: number; goals: number; count: Count | null;
}
export interface Goal {
  id: string; title: string; state: GoalState; why: string; good: string; credit: string; by: number | null; at: number | null; who: string; evidence: string;
}
export interface Review {
  id: string; team: string; pace: Pace; elapsed: number; example: number; finished_at: string; scenario_id: string; title: string; minutes: number; goals: Goal[]; count: Count;
  timeline: { at: number; kind: "event" | "decision"; title: string; who: string; note: string }[]; load: Record<string, number>; references: Reference[];
  before: { id: string; team: string; finished_at: string; count: Count; goals: Record<string, GoalState> } | null;
}
export interface Notes { next: Happening | null; goals: { id: string; title: string; by: number | null; good: string; done: boolean }[] }
export interface Choice { role: string; action: string; target: string }
export interface Server { id: "lmstudio" | "ollama"; name: string; ready: boolean; chat: string[] }

const at = (id: string, rest = "") => `/exercises/${encodeURIComponent(id)}${rest}`;
export const api = {
  scenarios: () => call<Scenario[]>("/scenarios"),
  addScenario: (content: string) => send<{ id: string }>("/scenarios", { content }),
  removeScenario: (id: string) => send(`/scenarios/${id}`, undefined, "DELETE"),
  models: () => call<Server[]>("/models"),
  exercises: () => call<Row[]>("/exercises"),
  exercise: (id: string) => call<Exercise>(at(id)),
  review: (id: string) => call<Review>(at(id, "/review")),
  notes: (id: string) => call<Notes>(at(id, "/notes")),
  begin: (body: object) => send<{ id: string }>("/exercises", body),
  remove: (id: string) => send(at(id), undefined, "DELETE"),
  sort: (id: string, text: string) => send<Choice[]>(at(id, "/sort"), { text }),
  act: (id: string, path: string, body?: object, method = "POST") => send(at(id, path), body, method),
};
