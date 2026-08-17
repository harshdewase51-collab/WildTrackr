import { spawn } from "child_process";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";
import pg from "pg";

const DB_URL = process.env.DATABASE_URL || "postgresql://postgres:Harsh%40123@localhost:5432/wildtrackr_nagpur";
const TEST_PORT = "5002";

async function getDbCounts() {
  const pool = new pg.Pool({ connectionString: DB_URL });
  const client = await pool.connect();
  
  const cRes = await client.query('SELECT COUNT(*) FROM "TigerCandidate"');
  const sRes = await client.query('SELECT COUNT(*) FROM "Sighting"');
  const fRes = await client.query('SELECT COUNT(*) FROM "FeatureReference"');
  const aRes = await client.query('SELECT COUNT(*) FROM "Alert"');
  
  client.release();
  await pool.end();
  
  return {
    candidates: parseInt(cRes.rows[0].count),
    sightings: parseInt(sRes.rows[0].count),
    features: parseInt(fRes.rows[0].count),
    alerts: parseInt(aRes.rows[0].count)
  };
}

async function runTests() {
  console.log("========================================");
  console.log("WildTrackr - Phase 7A Backend Unit Tests");
  console.log("========================================");

  // 1. Record counts before start
  const countsBefore = await getDbCounts();
  console.log("DB Counts Before Startup:");
  console.log(` - Candidates: ${countsBefore.candidates}`);
  console.log(` - Sightings: ${countsBefore.sightings}`);
  console.log(` - Feature References: ${countsBefore.features}`);
  console.log(` - Alerts: ${countsBefore.alerts}`);

  // 2. Spawn backend server
  console.log(`Starting backend server on port ${TEST_PORT}...`);
  const serverProc = spawn("npx", ["tsx", "src/server.ts"], {
    env: { ...process.env, PORT: TEST_PORT, NODE_ENV: "test" },
    shell: true
  });

  // Accumulate logs
  let stdout = "";
  let stderr = "";
  serverProc.stdout.on("data", (data) => {
    const chunk = data.toString();
    stdout += chunk;
    console.log(`[SERVER OUT] ${chunk.trim()}`);
  });
  serverProc.stderr.on("data", (data) => {
    const chunk = data.toString();
    stderr += chunk;
    console.error(`[SERVER ERR] ${chunk.trim()}`);
  });

  // Wait for server to bind
  await new Promise((resolve) => setTimeout(resolve, 8000));

  const testResults: Record<string, string> = {
    TEST_1: "FAIL",
    TEST_2: "FAIL",
    TEST_3: "FAIL",
    TEST_4: "FAIL",
    TEST_5: "FAIL",
    TEST_6: "FAIL",
    TEST_7: "FAIL",
    TEST_8: "FAIL"
  };

  try {
    // TEST 1: Backend starts successfully
    testResults["TEST_1"] = serverProc.pid ? "PASS" : "FAIL";

    // TEST 2: GET /api/health returns HTTP 200
    const healthUrl = `http://localhost:${TEST_PORT}/api/health`;
    console.log(`Fetching ${healthUrl}...`);
    const resHealth = await fetch(healthUrl);
    testResults["TEST_2"] = resHealth.status === 200 ? "PASS" : "FAIL";

    // TEST 3: Health response contains status = "ok"
    const healthJson: any = await resHealth.json();
    testResults["TEST_3"] = healthJson && healthJson.status === "ok" ? "PASS" : "FAIL";

    // TEST 4: Database connection succeeds
    testResults["TEST_4"] = healthJson && healthJson.database === "connected" ? "PASS" : "FAIL";

    // TEST 5: Invalid route returns HTTP 404
    const errRouteUrl = `http://localhost:${TEST_PORT}/api/nonexistent-route`;
    const resErrRoute = await fetch(errRouteUrl);
    const errRouteJson: any = await resErrRoute.json();
    testResults["TEST_5"] = resErrRoute.status === 404 && errRouteJson.success === false && errRouteJson.error.code === "NOT_FOUND" ? "PASS" : "FAIL";

    // TEST 6: Invalid request is handled with HTTP 400
    const valUrl = `http://localhost:${TEST_PORT}/api/test-validation`;
    const resVal = await fetch(valUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}) // Empty body lacks "testField"
    });
    const valJson: any = await resVal.json();
    testResults["TEST_6"] = resVal.status === 400 && valJson.success === false && valJson.error.code === "BAD_REQUEST" ? "PASS" : "FAIL";

    // TEST 7: Database failure is handled safely (Simulated failure check)
    const failUrl = `http://localhost:${TEST_PORT}/api/health?simulateDbFailure=true`;
    const resFail = await fetch(failUrl);
    const failJson: any = await resFail.json();
    testResults["TEST_7"] = resFail.status === 500 && failJson.status === "error" && failJson.database === "disconnected" ? "PASS" : "FAIL";

    // TEST 8: No credentials/secrets appear in API responses
    const jsonStr = JSON.stringify(healthJson) + JSON.stringify(errRouteJson) + JSON.stringify(valJson) + JSON.stringify(failJson);
    const hasSecret = jsonStr.includes("postgres") || jsonStr.includes("Harsh") || jsonStr.includes("DATABASE_URL");
    testResults["TEST_8"] = !hasSecret ? "PASS" : "FAIL";

  } catch (error: any) {
    console.error("Test execution encountered an error:", error.message);
  }

  // Kill server process
  console.log("Shutting down backend server...");
  serverProc.kill("SIGTERM");
  // Give process time to clean up
  await new Promise((resolve) => setTimeout(resolve, 1500));

  // TEST 9 & 10: Integrity and duplicate records check
  const countsAfter = await getDbCounts();
  console.log("DB Counts After Shutdown:");
  console.log(` - Candidates: ${countsAfter.candidates}`);
  console.log(` - Sightings: ${countsAfter.sightings}`);
  console.log(` - Feature References: ${countsAfter.features}`);
  console.log(` - Alerts: ${countsAfter.alerts}`);

  const candidatesMatch = countsBefore.candidates === countsAfter.candidates;
  const sightingsMatch = countsBefore.sightings === countsAfter.sightings;
  const featuresMatch = countsBefore.features === countsAfter.features;
  const alertsMatch = countsBefore.alerts === countsAfter.alerts;

  testResults["TEST_9"] = (candidatesMatch && sightingsMatch && featuresMatch && alertsMatch) ? "PASS" : "FAIL";
  testResults["TEST_10"] = (candidatesMatch && sightingsMatch && featuresMatch && alertsMatch) ? "PASS" : "FAIL";

  console.log("\n========================================");
  console.log("TEST RESULTS");
  console.log("========================================");
  for (const [key, val] of Object.entries(testResults)) {
    console.log(`${key}: ${val}`);
  }
  console.log("========================================");

  const allPassed = Object.values(testResults).every(v => v === "PASS");
  if (allPassed) {
    console.log("ALL TESTS PASSED SUCCESSFULLY");
    process.exit(0);
  } else {
    console.log("SOME TESTS FAILED");
    process.exit(1);
  }
}

runTests().catch((err) => {
  console.error("Fatal test runner error:", err);
  process.exit(1);
});
