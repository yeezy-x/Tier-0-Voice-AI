"use client";

import { useEffect, useState } from "react";
import { checkBackendHealth } from "../lib/api";

export default function Home() {
  const [status, setStatus] = useState("Connecting...");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function connect() {
      try {
        const data = await checkBackendHealth();
        setStatus(data.status);
      } catch {
        setStatus("Disconnected");
      } finally {
        setLoading(false);
      }
    }

    connect();
  }, []);

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4">
      <h1 className="text-4xl font-bold">Tier Zero</h1>

      <p className="text-gray-500">
        Voice AI Without Unnecessary Inference
      </p>

      <div className="rounded-lg border p-6">
        <p>Backend Status</p>

        <p className="mt-2 font-semibold">
          {loading ? "Connecting..." : status}
        </p>
      </div>
    </main>
  );
}