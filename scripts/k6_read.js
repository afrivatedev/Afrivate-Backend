// Read-only load check against the live API.
// Install k6, then: k6 run scripts/k6_read.js
// Point it elsewhere with: k6 run -e API_BASE=https://example.com scripts/k6_read.js
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 10,
  duration: "30s",
  thresholds: {
    http_req_failed: ["rate<0.05"],
  },
};

const BASE = __ENV.API_BASE || "https://afrivate-backend-0z4m.onrender.com";

export default function () {
  const health = http.get(`${BASE}/api/health/`);
  check(health, { "health is 200": (res) => res.status === 200 });

  const opportunities = http.get(`${BASE}/api/opportunities/?is_open=true&page_size=5`);
  check(opportunities, { "opportunities is 200": (res) => res.status === 200 });

  sleep(1);
}
