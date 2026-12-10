import { Link } from "react-router-dom";

const areas = [
  "Model thresholds and inference policy",
  "Notification preferences",
  "Camera and streaming defaults",
  "Data retention periods",
];

export default function Settings() {
  return (
    <section className="mx-auto max-w-3xl space-y-5 np-card p-6">
      <div>
        <h1 className="np-page-title">System settings</h1>
        <p className="mt-2 text-[14px] text-[#B8C4D6]">These organization-wide settings are not configurable from this application yet.</p>
      </div>
      <div role="status" className="rounded-lg border border-amber-400/35 bg-amber-500/10 p-4 text-[14px] text-amber-100">
        No changes have been saved. The controls for these settings are not connected to a server configuration service.
      </div>
      <ul className="list-disc space-y-2 pl-5 text-[14px] text-[#F1F5F9]">
        {areas.map((area) => <li key={area}>{area}</li>)}
      </ul>
      <Link className="np-btn" to="/app/admin">Return to administration</Link>
    </section>
  );
}
