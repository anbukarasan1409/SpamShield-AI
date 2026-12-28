"use client";

import { useQuery } from "@tanstack/react-query";

import { getReadiness, type Readiness } from "./api";

const REFRESH_INTERVAL_MS = 10_000;

const HEADLINES: Record<Readiness["status"], string> = {
  ok: "All services are running",
  degraded: "Running with reduced features",
  unavailable: "Not ready",
};

const SERVICES: Record<string, { label: string; whenMissing: string }> = {
  database: { label: "Database", whenMissing: "The platform cannot work without it." },
  redis: {
    label: "Queue and cache",
    whenMissing: "Background work waits, and request limits are counted by each process.",
  },
  worker: { label: "Background worker", whenMissing: "Background work waits until it starts." },
  model: {
    label: "Detection model",
    whenMissing: "Messages are checked with rules only. Build the demo model to add predictions.",
  },
};

export function ServiceStatus() {
  const { data, isPending, isError } = useQuery({
    queryKey: ["system", "ready"],
    queryFn: ({ signal }) => getReadiness(signal),
    refetchInterval: REFRESH_INTERVAL_MS,
  });

  const headline = isPending
    ? "Checking services…"
    : isError
      ? "The API cannot be reached"
      : HEADLINES[data.status];

  return (
    <section aria-label="Service status">
      <p role="status" className="text-lg">
        {headline}
      </p>
      {isError && (
        <p className="mt-2 text-sm text-neutral-400">
          Check that the backend is running. This page tries again every 10 seconds.
        </p>
      )}
      {data && !isError && <ComponentList components={data.components} />}
    </section>
  );
}

function ComponentList({ components }: Pick<Readiness, "components">) {
  return (
    <ul className="mt-6 divide-y divide-neutral-800 border-y border-neutral-800">
      {components.map(({ name, status }) => {
        const service = SERVICES[name];
        const label = service?.label ?? name;
        const running = status === "ok";
        return (
          <li key={name} aria-label={label} className="py-3 text-sm">
            <div className="flex items-baseline justify-between gap-4">
              <span>{label}</span>
              <span className={running ? "text-neutral-400" : "text-amber-400"}>
                {running ? "Running" : "Not available"}
              </span>
            </div>
            {!running && service && <p className="mt-1 text-neutral-400">{service.whenMissing}</p>}
          </li>
        );
      })}
    </ul>
  );
}
