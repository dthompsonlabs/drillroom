import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";
import type { Goal, Review } from "../api";
import { api } from "../api";
import { Line, reached, STATE, Tape, time } from "../exercise";
import { Dialog, Loading, Page, plural, Problem, Status, when } from "../ui";

function Credit({ id, goal, onClose }: { id: string; goal: Goal; onClose: () => void }) {
  const client = useQueryClient();
  const [note, setNote] = useState(goal.credit);
  const save = useMutation({ mutationFn: (text: string) => api.act(id, "/credit", { goal: goal.id, note: text }, "PUT"), onSuccess: async () => { await client.invalidateQueries({ queryKey: ["review", id] }); onClose(); } });
  return (
    <Dialog title={`Credit: ${goal.title}`} onClose={onClose}>
      <form className="form" onSubmit={(event) => { event.preventDefault(); save.mutate(note); }}>
        <p>Rules can miss a good decision made another way. Your reason is shown in the review.</p>
        <label>What did the team do?<textarea value={note} required maxLength={500} onChange={(event) => setNote(event.target.value)} /></label>
        {save.error && <Problem error={save.error} />}
        <div className="actions"><button className="primary" disabled={save.isPending}>Give credit</button>{goal.credit && <button type="button" onClick={() => save.mutate("")}>Take credit back</button>}</div>
      </form>
    </Dialog>
  );
}

function GoalRow({ data, goal }: { data: Review; goal: Goal }) {
  const [open, setOpen] = useState(goal.state !== "met" && goal.state !== "credited");
  const [crediting, setCrediting] = useState(false);
  const { word, tone } = STATE[goal.state];
  const last = data.before?.goals[goal.id];
  const timed = data.pace !== "untimed";
  return (
    <li className="goal">
      <div className="verdict"><Status tone={tone}>{word}</Status>{last && last !== goal.state && <small>Last time: {STATE[last].word.toLowerCase()}</small>}</div>
      <div>
        <h3>{goal.title}</h3>
        <p>{goal.at !== null && timed && <time>{time(goal.at)}</time>} {goal.evidence}{goal.who && <span className="muted"> ({goal.who})</span>}</p>
        {goal.state === "late" && goal.by !== null && timed && <p className="muted">The goal was before {time(goal.by)}.</p>}
        {goal.credit && <p className="credit">{goal.credit}</p>}
        <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
          <summary>What good looks like<span className="hidden">: {goal.title}</span></summary>
          <p>{goal.good}</p>
          <p className="muted">{goal.why}</p>
          {goal.state !== "met" && <button type="button" onClick={() => setCrediting(true)}>{goal.credit ? "Change the credit" : "Credit this goal"}<span className="hidden">: {goal.title}</span></button>}
        </details>
      </div>
      {crediting && <Credit id={data.id} goal={goal} onClose={() => setCrediting(false)} />}
    </li>
  );
}

export function ReviewPage() {
  const { id = "" } = useParams();
  const query = useQuery({ queryKey: ["review", id], queryFn: () => api.review(id) });
  if (query.isPending) return <Loading what="the review" />;
  if (!query.data) return <Page title="Review">{query.error && <Problem error={query.error} />}<Link to={`/exercises/${id}`}>Go to the exercise</Link></Page>;
  const data = query.data;
  const timed = data.pace !== "untimed";
  const others = [data.count.late && `${data.count.late} late`, data.count.missed && `${data.count.missed} missed`, data.count.broken && `${data.count.broken} not kept`].filter(Boolean).join(", ");
  return (
    <>
      <Tape>A review of practice, not of a real incident.</Tape>
      <Page
        title={`${reached(data.count)} of ${data.goals.length} goals met`}
        lead={`${data.title}. ${data.team}, ${when(data.finished_at)}${data.example ? ", example" : ""}. ${others}`}
        actions={<><button type="button" onClick={() => print()}>Print</button><a className="button" href={`/api/exercises/${id}/review.md`} download>Download</a><Link className="button primary" to={`/start/${data.scenario_id}`}>Run it again</Link></>}
      >
        <div className="panel"><Line minutes={data.minutes} elapsed={data.elapsed} points={data.timeline} timed={timed} /></div>
        {data.before && <p className="compare">Last time, {data.before.team} met <strong>{reached(data.before.count)}</strong> of {data.goals.length}. <Link to={`/exercises/${data.before.id}/review`}>See that review</Link></p>}
        <section className="block">
          <h2>Goals</h2>
          <ul className="rows goals">{data.goals.map((goal) => <GoalRow key={goal.id} data={data} goal={goal} />)}</ul>
          <p className="muted small">Fixed rules compare each decision and its time with the scenario. AI has no part in this score.</p>
        </section>
        <div className="after">
          <section>
            <h2>Minute by minute</h2>
            <ol className="feed">
              {data.timeline.map((row, index) => (
                <li key={index} className={row.kind}>
                  <p className="meta">{timed && <time>{time(row.at)}</time>}<span>{row.kind === "event" ? "Event" : "Decision"}</span><span>{row.who}</span></p>
                  <h3>{row.title}</h3>
                  {row.note && <p>{row.note}</p>}
                </li>
              ))}
            </ol>
          </section>
          <section>
            <h2>Who decided</h2>
            <dl className="load">{Object.entries(data.load).map(([name, count]) => <div key={name}><dt>{name}</dt><dd>{plural(count, "decision")}</dd></div>)}</dl>
            <h2>Read more</h2>
            <ul className="bullets">{data.references.map((ref) => <li key={ref.url}><a href={ref.url} target="_blank" rel="noreferrer">{ref.title}</a></li>)}</ul>
          </section>
        </div>
      </Page>
    </>
  );
}
