import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import type { Row } from "../api";
import { api } from "../api";
import { reached, time } from "../exercise";
import { Dialog, Empty, Loading, Page, Problem, when } from "../ui";

export function Past() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["exercises"], queryFn: api.exercises });
  const [asking, setAsking] = useState<Row | null>(null);
  const remove = useMutation({ mutationFn: (id: string) => api.remove(id), onSuccess: () => { setAsking(null); return client.invalidateQueries({ queryKey: ["exercises"] }); } });
  return (
    <Page title="Past exercises" lead="Run the same scenario again in a few months and compare.">
      {query.error && <Problem error={query.error} retry={() => query.refetch()} />}
      {query.isPending && <Loading what="exercises" />}
      {query.data?.length === 0 && <Empty title="No exercises yet"><p>Choose a scenario to run the first one.</p><Link className="button" to="/">Scenarios</Link></Empty>}
      <ul className="rows past">
        {query.data?.map((row) => (
          <li key={row.id}>
            <div>
              <h2><Link to={row.state === "finished" ? `/exercises/${row.id}/review` : `/exercises/${row.id}`}>{row.title}</Link></h2>
              <p className="muted">{row.team}, {when(row.finished_at ?? row.created_at)}{row.example === 1 && ", example"}</p>
            </div>
            {row.count ? (
              <p className="tally"><strong>{reached(row.count)} of {row.goals}</strong> goals met<span className="squares" aria-hidden="true">{Array.from({ length: row.goals }, (_, index) => <i key={index} className={index < reached(row.count!) ? "on" : undefined} />)}</span></p>
            ) : <p className="tally">{row.state === "running" ? "Running" : "Paused"}{row.pace !== "untimed" && ` at ${time(row.elapsed)}`}</p>}
            <button type="button" className="quiet" onClick={() => setAsking(row)}>Delete<span className="hidden">: {row.title}, {row.team}</span></button>
          </li>
        ))}
      </ul>
      {asking && (
        <Dialog title="Delete this exercise?" onClose={() => setAsking(null)}>
          <p>{asking.title}, {asking.team}. This can't be undone.</p>
          {remove.error && <Problem error={remove.error} />}
          <div className="actions"><button type="button" className="danger" disabled={remove.isPending} onClick={() => remove.mutate(asking.id)}>Delete exercise</button></div>
        </Dialog>
      )}
    </Page>
  );
}
