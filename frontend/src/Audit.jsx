import { useState, useEffect } from "react";
import { api } from "./api";

export default function Audit({ user }) {
  const [data, setData] = useState(null);

  async function load() {
    setData(await api.getAccessLog(user.userId));
  }

  useEffect(() => { load(); }, [user.userId]);

  return (
    <section>
      <h2>Access log</h2>
      <button onClick={load}>Refresh</button>

      {data && data.result !== "ok" && (
        <p className="msg bad">{data.result}: {data.reason}</p>
      )}

      {data && data.decisions && data.decisions.map((d) => (
        <div className="card" key={d.id}>
          <div className="row">
            <strong>{d.userId}</strong>
            <span className={"badge " + (d.decision === "granted" ? "published" : "rejected")}>
              {d.decision}
            </span>
          </div>
          <small>{d.action} on project {d.projectId}</small>
          <small>{d.reason}</small>
          <small>{String(d.decidedAt).replace("T", " ").slice(0, 19)}</small>
        </div>
      ))}
    </section>
  );
}