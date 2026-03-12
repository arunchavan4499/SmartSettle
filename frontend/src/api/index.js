// API module — will connect to FastAPI backend at /api/*
// Vite proxy forwards /api/* → http://localhost:8000

const BASE = "/api";

// POST /api/schedule
// Sends CSV file + scheduling options, returns assignments + cost + stats
export async function scheduleTransactions(file, options = {}) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("options", JSON.stringify(options));

  const res = await fetch(`${BASE}/schedule`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(`Schedule failed: ${res.statusText}`);
  return res.json();
}

// POST /api/verify
// Sends transactions CSV + submission JSON, returns validation result
export async function verifySubmission(transactionsFile, submissionFile) {
  const formData = new FormData();
  formData.append("transactions", transactionsFile);
  formData.append("submission", submissionFile);

  const res = await fetch(`${BASE}/verify`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error(`Verify failed: ${res.statusText}`);
  return res.json();
}

// GET /api/channels
export async function fetchChannels() {
  const res = await fetch(`${BASE}/channels`);
  if (!res.ok) throw new Error(`Channels fetch failed: ${res.statusText}`);
  return res.json();
}

// GET /api/health
export async function fetchHealth() {
  const res = await fetch(`${BASE}/health`);
  if (!res.ok) throw new Error(`Health check failed: ${res.statusText}`);
  return res.json();
}
