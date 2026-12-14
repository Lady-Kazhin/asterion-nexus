import { useState } from "react";
import Documents from "./Documents";
import Booking from "./Booking";
import Inspections from "./Inspections";
import Audit from "./Audit";

// کاربران نمونه (همون‌هایی که seed.py ساخته)
const USERS = [
  { userId: "u_pm", name: "Priya Manager", role: "ProjectManager" },
  { userId: "u_auth", name: "Alex Author", role: "Author" },
  { userId: "u_rev", name: "Rae Reviewer", role: "DocumentReviewer" },
  { userId: "u_rev2", name: "Ray Reviewer", role: "DocumentReviewer" },
  { userId: "u_steward", name: "Kim Steward", role: "KnowledgeSteward" },
  { userId: "u_eng", name: "Eli Engineer", role: "Engineer" },
  { userId: "u_dup", name: "Dana Duplicate", role: "Engineer" },
  { userId: "u_client", name: "Cleo Client", role: "ClientRepresentative" },
  { userId: "u_sup", name: "Sid Supervisor", role: "Supervisor" },
];

const TABS = [
  { id: "documents", label: "Documents" },
  { id: "booking", label: "Booking" },
  { id: "inspections", label: "Inspections" },
];

export default function App() {
  const [userId, setUserId] = useState("u_pm");
  const [tab, setTab] = useState("documents");
  const user = USERS.find((u) => u.userId === userId);

  // تب Audit فقط برای سرپرست دیده می‌شه
  const tabs = user.role === "Supervisor"
    ? [...TABS, { id: "audit", label: "Audit" }] : TABS;
  const activeTab = tabs.some((t) => t.id === tab) ? tab : "documents";

  return (
    <div className="app">
      <header>
        <h1>Asterion Nexus</h1>
        <label>
          Signed in as
          <select value={userId} onChange={(e) => setUserId(e.target.value)}>
            {USERS.map((u) => (
              <option key={u.userId} value={u.userId}>
                {u.name} ({u.role})
              </option>
            ))}
          </select>
        </label>
      </header>

      <nav>
        {tabs.map((t) => (
          <button key={t.id} className={activeTab === t.id ? "active" : ""}
                  onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      {activeTab === "documents" && <Documents user={user} />}
      {activeTab === "booking" && <Booking user={user} />}
      {activeTab === "inspections" && <Inspections user={user} />}
      {activeTab === "audit" && <Audit user={user} />}
    </div>
  );
}