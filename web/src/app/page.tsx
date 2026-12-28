import { ServiceStatus } from "@/features/system/service-status";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6 py-16">
      <h1 className="text-2xl font-semibold tracking-tight">SpamShield AI</h1>
      <p className="mt-2 mb-10 text-neutral-400">
        The new interface is being built. For now, this page shows whether the platform behind it is
        running.
      </p>
      <ServiceStatus />
    </main>
  );
}
