import { useState } from "react";
import { api, localIso } from "./api";

export default function Booking({ user }) {
  // پیش‌فرض: فردا ساعت ۹ تا ۱۲
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const day = localIso(tomorrow).slice(0, 10);

  const [projectId, setProjectId] = useState("P1");
  const [start, setStart] = useState(day + "T09:00");
  const [end, setEnd] = useState(day + "T12:00");
  const [skills, setSkills] = useState("welding");
  const [found, setFound] = useState(null);     // نتیجه‌ی جستجو
  const [message, setMessage] = useState(null); // نتیجه‌ی آخرین رزرو

  async function load() {
    setFound(await api.findSpecialists(user.userId, projectId, start, end, skills));
  }

  async function search() {
    setMessage(null);
    await load();
  }

  async function book(specialistId) {
    const result = await api.book(user.userId, specialistId, projectId, start, end, skills);
    setMessage(result);
    await load(); // لیست تازه می‌شه تا وضعیت جدید دیده بشه
  }

  return (
    <section>
      <h2>Book a specialist</h2>

      <div className="card">
        <label>Project
          <select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
            <option value="P1">P1 - Pipeline Inspection</option>
            <option value="P2">P2 - Bridge Survey</option>
            <option value="P3">P3 - Refinery Audit</option>
          </select>
        </label>
        <label>Start
          <input type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label>End
          <input type="datetime-local" value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
        <label>Required skills
          <input value={skills} onChange={(e) => setSkills(e.target.value)} />
        </label>
        <button onClick={search}>Search specialists</button>
      </div>

      {message && (
        <p className={message.result === "confirmed" ? "msg ok" : "msg bad"}>
          {message.result}: {message.reason}
        </p>
      )}

      {found && found.result !== "ok" && (
        <p className="msg bad">{found.result}: {found.reason}</p>
      )}

      {found && found.specialists && found.specialists.map((s) => (
        <div className="card" key={s.specialistId}>
          <div className="row">
            <strong>{s.name}</strong>
            <span className={"badge " + (s.status === "Eligible" ? "published" : "rejected")}>
              {s.status}
            </span>
          </div>
          <small>{s.specialistId} · {s.skills}</small>
          {s.status === "Eligible" && (
            <button onClick={() => book(s.specialistId)}>Book</button>
          )}
        </div>
      ))}

      {found && found.result === "ok" && found.specialists.length === 0 && (
        <p>No specialist matches these skills and dates.</p>
      )}
    </section>
  );
}