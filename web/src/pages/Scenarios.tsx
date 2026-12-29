import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import type { Row, Scenario } from "../api";
import { api } from "../api";
import { Line, time } from "../exercise";
import { Dialog, Loading, Page, plural, Problem } from "../ui";

function Going({ row }: { row: Row }) {
  return (
    <section className="panel going">
      <div>
        <p className="muted">{row.state === "running" ? "Running now" : "Paused"}{row.example === 1 && ", example"}</p>
        <h2>{row.title}</h2>
        <p>{row.team}. {row.pace === "untimed" ? "No clock." : `${time(row.elapsed)} of ${row.minutes}:00.`}</p>
      </div>
      <Line minutes={row.minutes} elapsed={row.elapsed} points={[]} timed={row.pace !== "untimed"} />
      <Link className="button primary" to={`/exercises/${row.id}`}>Continue<span className="hidden"> {row.title}, {row.team}</span></Link>
    </section>
  );
}

function Card({ item }: { item: Scenario }) {
  const client = useQueryClient();
  const [asking, setAsking] = useState(false);
  const remove = useMutation({ mutationFn: () => api.removeScenario(item.id), onSuccess: () => client.invalidateQueries({ queryKey: ["scenarios"] }) });
  return (
    <li className="panel scenario">
      <div>
        <h3>{item.title}</h3>
        <p>{item.summary}</p>
        <ul className="bullets">{item.practices.map((text) => <li key={text}>{text}</li>)}</ul>
      </div>
      <div className="side-facts">
        <p><strong>{item.minutes} minutes</strong><small>{plural(item.roles.length, "role")}, {plural(item.goals, "goal")}</small></p>
        <Link className="button primary" to={`/start/${item.id}`}>Set up<span className="hidden"> {item.title}</span></Link>
        {!item.built_in && <button type="button" className="quiet" onClick={() => setAsking(true)}>Delete<span className="hidden"> {item.title}</span></button>}
      </div>
      {asking && (
        <Dialog title="Delete this scenario?" onClose={() => setAsking(false)}>
          <p>Exercises you already ran with it are kept.</p>
          {remove.error && <Problem error={remove.error} />}
          <div className="actions"><button type="button" className="danger" onClick={() => remove.mutate()}>Delete scenario</button></div>
        </Dialog>
      )}
    </li>
  );
}

function Own() {
  const client = useQueryClient();
  const add = useMutation({ mutationFn: async (file: File) => {
    if (file.size > 200_000) throw new Error("This file is too large. The limit is 200 KB.");
    return api.addScenario(await file.text());
  }, onSuccess: () => client.invalidateQueries({ queryKey: ["scenarios"] }) });
  return (
    <section className="block">
      <h2>Write your own</h2>
      <p className="muted">A scenario is one readable JSON file. <a href="/api/scenarios/dental-ransomware.json" download>Download one as a starting point</a>, change it and add it here. Use made-up names, not a real incident.</p>
      <div className="actions own">
        <label className="button file">Add a scenario file<input type="file" accept=".json,application/json" onChange={(event) => { const file = event.target.files?.[0]; if (file) add.mutate(file); event.target.value = ""; }} /></label>
        {add.isSuccess && <p role="status">Added to the list above.</p>}
      </div>
      {add.error && <Problem error={add.error} />}
    </section>
  );
}

export function Scenarios() {
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const exercises = useQuery({ queryKey: ["exercises"], queryFn: api.exercises });
  const open = exercises.data?.filter((row) => row.state !== "finished") ?? [];
  const error = scenarios.error ?? exercises.error;
  return (
    <Page title="Practice an incident before you have one" lead="Events arrive on a clock, your team decides, and the review shows what was decided, when, and what was missed. Everyone can sit around one screen.">
      {error && <Problem error={error} />}
      {open.map((row) => <Going key={row.id} row={row} />)}
      <section className={open.length > 0 ? "block" : undefined}>
        <h2 className="list-head">Choose a scenario</h2>
        {scenarios.isPending && <Loading what="scenarios" />}
        <ul className="scenarios">{scenarios.data?.map((item) => <Card key={item.id} item={item} />)}</ul>
      </section>
      <Own />
      <p className="real muted">In a real incident, call a professional and your insurer. This app is for practice and gives no advice about a real one.</p>
    </Page>
  );
}
