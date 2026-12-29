import { useMutation, useQuery } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import type { Pace } from "../api";
import { api } from "../api";
import { PACES } from "../exercise";
import { Loading, Missing, Page, Problem } from "../ui";

export function Start() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const models = useQuery({ queryKey: ["models"], queryFn: api.models });
  const [team, setTeam] = useState("");
  const [pace, setPace] = useState<Pace>("full");
  const [model, setModel] = useState("");
  const begin = useMutation({
    mutationFn: () => api.begin({ scenario: id, team, pace, ...(model ? { place: model.slice(0, model.indexOf(" ")), model: model.slice(model.indexOf(" ") + 1) } : {}) }),
    onSuccess: (made) => navigate(`/exercises/${made.id}`),
  });
  if (scenarios.isPending) return <Loading what="the scenario" />;
  const item = scenarios.data?.find((one) => one.id === id);
  if (!item) return <Missing />;
  const choices = (models.data ?? []).flatMap((server) => server.chat.map((name) => ({ key: `${server.id} ${name}`, label: `${name} in ${server.name}` })));
  return (
    <Page title={item.title} lead={item.summary}>
      <div className="setup">
        <form className="form" onSubmit={(event: FormEvent) => { event.preventDefault(); begin.mutate(); }}>
          <label>Team name<input value={team} required maxLength={120} onChange={(event) => setTeam(event.target.value)} /></label>
          <fieldset>
            <legend>Pace</legend>
            {(Object.keys(PACES) as Pace[]).map((key) => (
              <label key={key} className="check pace">
                <input type="radio" name="pace" checked={pace === key} onChange={() => setPace(key)} />
                <span>{PACES[key].name}<small>{PACES[key].about(item.minutes)}</small></span>
              </label>
            ))}
          </fieldset>
          <label>
            Who plays the people in the story
            <select value={model} onChange={(event) => setModel(event.target.value)}>
              <option value="">Prepared lines, no AI needed</option>
              {choices.map((choice) => <option key={choice.key} value={choice.key}>{choice.label}</option>)}
            </select>
            <small>A model on this computer can answer your questions in character and sort decisions you type. It never affects the score. {choices.length === 0 && "Start LM Studio or Ollama to choose one."}</small>
          </label>
          {begin.error && <Problem error={begin.error} />}
          <div className="actions"><button className="primary" disabled={begin.isPending}>Open the exercise room</button></div>
        </form>
        <aside className="panel brief-side">
          <h2>{item.company}</h2>
          <p>{item.briefing}</p>
          <h3>Roles to share out</h3>
          <dl className="roles">{item.roles.map((role) => <div key={role.id}><dt>{role.name}</dt><dd>{role.about}</dd></div>)}</dl>
          <h3>Based on public guidance</h3>
          <ul className="bullets">{item.references.map((ref) => <li key={ref.url}><a href={ref.url} target="_blank" rel="noreferrer">{ref.title}</a></li>)}</ul>
        </aside>
      </div>
    </Page>
  );
}
