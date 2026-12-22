import { useState } from "react";
import { SCREENS } from "./screens";

export default function App() {
  const [active, setActive] = useState<string>(SCREENS[0].id);
  const screen = SCREENS.find((s) => s.id === active)!;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4">
        <h1 className="text-lg font-semibold">Earshot</h1>
        <p className="text-sm text-slate-500">Interaction QA and compliance scoring · Cedarline (fictional)</p>
      </header>
      <div className="flex">
        <nav className="w-56 border-r bg-white p-3">
          {SCREENS.map((s) => (
            <button
              key={s.id}
              onClick={() => setActive(s.id)}
              className={`block w-full rounded px-3 py-2 text-left text-sm ${
                s.id === active ? "bg-slate-900 text-white" : "hover:bg-slate-100"
              }`}
            >
              {s.title}
            </button>
          ))}
        </nav>
        <main className="flex-1 p-6">
          <h2 className="text-xl font-semibold">{screen.title}</h2>
          <p className="mt-2 text-sm text-slate-600">{screen.note}</p>
          <p className="mt-6 text-sm text-slate-400">Not built yet.</p>
        </main>
      </div>
    </div>
  );
}
