import { Link } from "react-router-dom";

const areas = [
  "Model thresholds and inference policy",
  "Notification preferences",
  "Camera and streaming defaults",
  "Data retention periods",
];

export default function Settings() {
  return (
    <section className="mx-auto max-w-3xl space-y-5 glass-panel p-6">
      <div>
        <h1 className="text-2xl font-semibold">System settings</h1>
        <p className="mt-2 text-sm text-white/70">These organization-wide settings are not configurable from this application yet.</p>
      </div>
      <div role="status" className="border border-amber-200/30 bg-amber-950/20 p-4 text-amber-100">
        No changes have been saved. The controls for these settings are not connected to a server configuration service.
      </div>
      <ul className="list-disc space-y-2 pl-5 text-sm text-white/75">
        {areas.map((area) => <li key={area}>{area}</li>)}
      </ul>
      <Link className="inline-flex min-h-11 items-center border border-white/25 px-4 py-2 text-sm hover:bg-white/10" to="/app/admin">Return to administration</Link>
    </section>
  );
}
