import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import type { Choice, Exercise } from "../api";
import { api } from "../api";
import { Line, PACES, Tape, time } from "../exercise";
import { Dialog, Loading, Page, Problem } from "../ui";

const KIND = { call: "Phone call", report: "Report", email: "Email", screen: "On a screen" } as const;

function useAct(id: string, done?: () => void) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ path, body, method }: { path: string; body?: object; method?: string }) => api.act(id, path, body, method),
    onSuccess: done,
    onSettled: () => Promise.all([client.invalidateQueries({ queryKey: ["exercise", id] }), client.invalidateQueries({ queryKey: ["notes", id] })]),
  });
}

function ClockPanel({ data }: { data: Exercise }) {
  const act = useAct(data.id);
  const timed = data.pace !== "untimed";
  const running = data.state === "running";
  const points = [...data.events.map((item) => ({ at: item.at, kind: "event" as const })), ...data.decisions.map((item) => ({ at: item.at, kind: "decision" as const }))];
  return (
    <section className="clock panel" aria-label="Exercise clock">
      <div className="dial">
        {timed ? (
          <p><span className="digits">{time(data.elapsed)}</span><small>of {data.minutes}:00{data.pace === "full" ? "" : `, ${PACES[data.pace].name.toLowerCase()}`}</small></p>
        ) : <p><span className="digits">{data.events.length}</span><small>{data.events.length === 1 ? "event so far" : "events so far"}, no clock</small></p>}
        <div className="actions">
          {timed && !data.over && <button type="button" className={running ? undefined : "primary"} disabled={act.isPending} onClick={() => act.mutate({ path: "/clock", body: { run: !running } })}>{running ? "Pause" : data.elapsed ? "Resume" : "Start the clock"}</button>}
          {!data.over && <button type="button" className={timed ? undefined : "primary"} disabled={act.isPending} onClick={() => act.mutate({ path: "/next" })}>Next event</button>}
        </div>
      </div>
      <Line minutes={data.minutes} elapsed={data.elapsed} points={points} timed={timed} />
      {data.over && <p role="status"><strong>The time is over.</strong> Add any last decision, then finish to see the review.</p>}
      {act.error && <Problem error={act.error} />}
    </section>
  );
}

function Pick({ data, choice, onChange }: { data: Exercise; choice: Choice; onChange: (choice: Choice) => void }) {
  const action = data.actions.find((item) => item.id === choice.action);
  return (
    <div className="pick-row">
      <label>Who<select required value={choice.role} onChange={(event) => onChange({ ...choice, role: event.target.value })}><option value="" disabled>Choose</option>{data.roles.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Does what<select required value={choice.action} onChange={(event) => { const next = data.actions.find((item) => item.id === event.target.value); onChange({ ...choice, action: event.target.value, target: next?.targets.length === 1 ? next.targets[0] ?? "" : "" }); }}><option value="" disabled>Choose</option>{data.actions.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      <label>To what or whom<select required value={choice.target} disabled={!action} onChange={(event) => onChange({ ...choice, target: event.target.value })}><option value="" disabled>Choose</option>{action?.targets.map((key) => <option key={key} value={key}>{data.targets[key]}</option>)}</select></label>
    </div>
  );
}

const BLANK: Choice = { role: "", action: "", target: "" };

function Decide({ data }: { data: Exercise }) {
  const [choice, setChoice] = useState<Choice>(BLANK);
  const [note, setNote] = useState("");
  const act = useAct(data.id, () => { setChoice({ ...BLANK, role: choice.role }); setNote(""); });
  return (
    <form className="decide" onSubmit={(event: FormEvent) => { event.preventDefault(); act.mutate({ path: "/decisions", body: { ...choice, note } }); }}>
      <Pick data={data} choice={choice} onChange={setChoice} />
      <label>Note (optional)<input value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} /></label>
      {act.error && <Problem error={act.error} />}
      <div className="actions"><button className="primary" disabled={act.isPending}>Log this decision</button></div>
    </form>
  );
}

function Suggested({ data, first, onGone }: { data: Exercise; first: Choice; onGone: () => void }) {
  const [choice, setChoice] = useState(first);
  const act = useAct(data.id, onGone);
  return (
    <li>
      <form className="decide" onSubmit={(event) => { event.preventDefault(); act.mutate({ path: "/decisions", body: choice }); }}>
        <Pick data={data} choice={choice} onChange={setChoice} />
        {act.error && <Problem error={act.error} />}
        <div className="actions"><button className="primary" disabled={act.isPending}>Log this decision</button><button type="button" onClick={onGone}>Leave it out</button></div>
      </form>
    </li>
  );
}

function OwnWords({ data }: { data: Exercise }) {
  const [text, setText] = useState("");
  const [rows, setRows] = useState<(Choice & { key: number })[] | null>(null);
  const sort = useMutation({ mutationFn: () => api.sort(data.id, text), onSuccess: (found) => { setRows(found.map((row, index) => ({ ...row, key: Date.now() + index }))); if (found.length) setText(""); } });
  return (
    <details className="own-words">
      <summary>Type it in your own words</summary>
      <form className="decide" onSubmit={(event) => { event.preventDefault(); sort.mutate(); }}>
        <label>What did the team decide?<input value={text} required maxLength={1000} onChange={(event) => setText(event.target.value)} /></label>
        {sort.error && <Problem error={sort.error} />}
        <div className="actions"><button disabled={sort.isPending}>{sort.isPending ? "Sorting" : "Sort it with AI"}</button><small>Nothing is logged until you check it.</small></div>
      </form>
      {rows?.length === 0 && <p role="status">No decision was recognized. Choose it from the lists above.</p>}
      {rows && rows.length > 0 && <ul className="suggested">{rows.map((row) => <Suggested key={row.key} data={data} first={{ role: row.role, action: row.action, target: row.target }} onGone={() => setRows(rows.length === 1 ? null : rows.filter((one) => one.key !== row.key))} />)}</ul>}
    </details>
  );
}

function Log({ data }: { data: Exercise }) {
  const act = useAct(data.id);
  const last = data.decisions.at(-1);
  if (!last) return <p className="muted">Nothing decided yet.</p>;
  return (
    <>
      <ol className="log">
        {[...data.decisions].reverse().map((item) => (
          <li key={item.id}>
            {data.pace !== "untimed" && <time>{time(item.at)}</time>}
            <div><p><strong>{item.words}</strong></p><small>{item.who}{item.note && `. ${item.note}`}</small></div>
            {item.id === last.id && data.elapsed - item.at <= 60 && <button type="button" className="quiet" disabled={act.isPending} onClick={() => act.mutate({ path: `/decisions/${item.id}`, method: "DELETE" })}>Undo<span className="hidden">: {item.words}</span></button>}
          </li>
        ))}
      </ol>
      {act.error && <Problem error={act.error} />}
    </>
  );
}

const ORIGIN = { ai: "Played by AI", prepared: "Prepared line", replaced: "Prepared line, because the AI's reply couldn't be used" } as const;

function Talk({ data }: { data: Exercise }) {
  const [picked, setWho] = useState("");
  const who = picked || (data.characters[0]?.id ?? "");
  const [question, setQuestion] = useState("");
  const act = useAct(data.id, () => setQuestion(""));
  const person = data.characters.find((item) => item.id === who);
  const ask = (text: string) => act.mutate({ path: "/ask", body: { character: who, question: text } });
  return (
    <section className="talk">
      <h2>Ask someone</h2>
      <p className="muted small">A question is not a decision. Log decisions above.</p>
      <form className="decide" onSubmit={(event) => { event.preventDefault(); ask(question); }}>
        <label>Who<select value={who} onChange={(event) => setWho(event.target.value)}>{data.characters.map((item) => <option key={item.id} value={item.id}>{item.name}, {item.role.toLowerCase()}</option>)}</select></label>
        <div className="asks">{person?.asks.map((text) => <button key={text} type="button" disabled={act.isPending} onClick={() => ask(text)}>{text}</button>)}</div>
        <label>Your own question<input value={question} required maxLength={500} onChange={(event) => setQuestion(event.target.value)} /></label>
        <div className="actions"><button disabled={act.isPending}>{act.isPending ? "Waiting for an answer" : "Ask"}</button></div>
      </form>
      {act.error && <Problem error={act.error} />}
      <ul className="chat" aria-live="polite">
        {[...data.messages].reverse().map((item) => (
          <li key={item.id}>
            <p className="asked">{item.question}</p>
            <p className="said"><strong>{item.name}</strong> {item.reply}</p>
            <small>{ORIGIN[item.origin]}{item.model && ` (${item.model})`}</small>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Facilitator({ data }: { data: Exercise }) {
  const [open, setOpen] = useState(false);
  const notes = useQuery({ queryKey: ["notes", data.id], queryFn: () => api.notes(data.id), enabled: open, refetchInterval: open && data.state === "running" ? 5000 : false });
  return (
    <details className="block" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Facilitator notes (these give the answers away)</summary>
      {notes.error && <Problem error={notes.error} />}
      {notes.data && (
        <div className="panel facilitator">
          <p><strong>Next:</strong> {notes.data.next ? `${notes.data.next.title}${data.pace === "untimed" ? "" : ` at ${time(notes.data.next.at)}`}` : "Nothing more will happen"}</p>
          <ul>{notes.data.goals.map((goal) => <li key={goal.id}><strong>{goal.title}</strong>{goal.by !== null && data.pace !== "untimed" && ` (before ${goal.by}:00)`}{goal.done && ", done so far"}<small>{goal.good}</small></li>)}</ul>
        </div>
      )}
    </details>
  );
}

function Finish({ data }: { data: Exercise }) {
  const navigate = useNavigate();
  const [asking, setAsking] = useState(false);
  const act = useAct(data.id, () => navigate(`/exercises/${data.id}/review`));
  return (
    <>
      <button type="button" className={data.over ? "primary" : undefined} onClick={() => (data.over ? act.mutate({ path: "/finish" }) : setAsking(true))}>Finish</button>
      {asking && (
        <Dialog title="Finish early?" onClose={() => setAsking(false)}>
          <p>Goals that nobody has reached yet will count as missed. You can't reopen the exercise.</p>
          {act.error && <Problem error={act.error} />}
          <div className="actions"><button type="button" className="primary" disabled={act.isPending} onClick={() => act.mutate({ path: "/finish" })}>Finish and see the review</button></div>
        </Dialog>
      )}
    </>
  );
}

export function RoomPage() {
  const { id = "" } = useParams();
  const query = useQuery({ queryKey: ["exercise", id], queryFn: () => api.exercise(id), refetchInterval: (state) => (state.state.data?.state === "running" ? 1000 : false) });
  if (query.isPending) return <Loading what="the exercise" />;
  if (!query.data) return <Page title="Exercise">{query.error && <Problem error={query.error} retry={() => query.refetch()} />}</Page>;
  const data = query.data;
  if (data.state === "finished") return <Page title={data.title} lead="This exercise is finished."><Link className="button primary" to={`/exercises/${id}/review`}>See the review</Link></Page>;
  const [latest, ...older] = [...data.events].reverse();
  return (
    <>
      <Tape />
      <Page title={data.title} lead={`${data.company}. Team: ${data.team}`} actions={<Finish data={data} />}>
        {query.error && <Problem error={query.error} retry={() => query.refetch()} />}
        <ClockPanel data={data} />
        <div className="room">
          <section>
            <h2>What has happened</h2>
            <div aria-live="polite">
              {latest && (
                <article className="latest" key={latest.id}>
                  <p className="meta">{data.pace !== "untimed" && <time>{time(latest.at)}</time>}<span>{KIND[latest.kind]}</span><span>{latest.from}</span></p>
                  <h3>{latest.title}</h3>
                  <p>{latest.text}</p>
                </article>
              )}
            </div>
            <a className="button jump" href="#decide">Decide what to do</a>
            <ol className="feed">
              {older.map((item) => (
                <li key={item.id}>
                  <p className="meta">{data.pace !== "untimed" && <time>{time(item.at)}</time>}<span>{KIND[item.kind]}</span><span>{item.from}</span></p>
                  <h3>{item.title}</h3>
                  <p>{item.text}</p>
                </li>
              ))}
            </ol>
            <details open={data.elapsed === 0}><summary>The company</summary><p className="panel">{data.briefing}</p></details>
          </section>
          <section className="desk">
            <h2 id="decide" tabIndex={-1}>What do you do?</h2>
            <Decide data={data} />
            {data.place && <OwnWords data={data} />}
            <h2>Decision log</h2>
            <Log data={data} />
            {data.characters.length > 0 && <Talk data={data} />}
          </section>
        </div>
        <Facilitator data={data} />
      </Page>
    </>
  );
}
