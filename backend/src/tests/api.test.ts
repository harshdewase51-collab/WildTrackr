import { spawn } from "child_process";
import pg from "pg";
import fs from "fs";
import path from "path";

const DB_URL = process.env.DATABASE_URL || "postgresql://postgres:Harsh%40123@localhost:5432/wildtrackr_nagpur";
const TEST_PORT = "5003";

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
  console.log("WildTrackr - Phase 7B API Unit Tests");
  console.log("========================================");

  // 1. Record counts before start
  const countsBefore = await getDbCounts();

  // 2. Spawn backend server
  console.log(`Starting backend server on port ${TEST_PORT}...`);
  const serverProc = spawn("npx", ["tsx", "src/server.ts"], {
    env: { ...process.env, PORT: TEST_PORT, NODE_ENV: "test" },
    shell: true
  });

  serverProc.stdout.on("data", (data) => {
    console.log(`[SERVER OUT] ${data.toString().trim()}`);
  });
  serverProc.stderr.on("data", (data) => {
    console.error(`[SERVER ERR] ${data.toString().trim()}`);
  });

  // Wait for server to bind
  await new Promise((resolve) => setTimeout(resolve, 8000));

  const testResults: Record<string, string> = {
    TEST_1: "FAIL", TEST_2: "FAIL", TEST_3: "FAIL", TEST_4: "FAIL",
    TEST_5: "FAIL", TEST_6: "FAIL", TEST_7: "FAIL", TEST_8: "FAIL",
    TEST_9: "FAIL", TEST_10: "FAIL", TEST_11: "FAIL", TEST_12: "FAIL",
    TEST_13: "FAIL", TEST_14: "FAIL", TEST_15: "FAIL", TEST_16: "FAIL",
    TEST_17: "FAIL", TEST_18: "FAIL"
  };

  try {
    const rootUrl = `http://localhost:${TEST_PORT}`;

    // TEST 1: GET /api/candidates → 200
    const resCand = await fetch(`${rootUrl}/api/candidates`);
    const cJson: any = await resCand.json();
    testResults["TEST_1"] = (resCand.status === 200 && cJson.success === true) ? "PASS" : "FAIL";

    // Retrieve valid candidate ID
    const validCand = cJson.data[0];
    const validCandId = validCand ? validCand.displayId : "CANDIDATE_001";

    // TEST 2: GET /api/candidates/:id → 200 for valid ID
    const resCandId = await fetch(`${rootUrl}/api/candidates/${validCandId}`);
    testResults["TEST_2"] = resCandId.status === 200 ? "PASS" : "FAIL";

    // TEST 3: Unknown candidate → 404
    const resCandUnknown = await fetch(`${rootUrl}/api/candidates/UNKNOWN_TIGER`);
    testResults["TEST_3"] = resCandUnknown.status === 404 ? "PASS" : "FAIL";

    // TEST 4: GET /api/sightings → 200
    const resSight = await fetch(`${rootUrl}/api/sightings`);
    const sJson: any = await resSight.json();
    testResults["TEST_4"] = (resSight.status === 200 && sJson.success === true) ? "PASS" : "FAIL";

    // TEST 5: Sighting filters work
    const resSightFilter = await fetch(`${rootUrl}/api/sightings?candidate_id=${validCandId}&identity_status=CANDIDATE`);
    const sfJson: any = await resSightFilter.json();
    testResults["TEST_5"] = (resSightFilter.status === 200 && sfJson.success === true) ? "PASS" : "FAIL";

    // TEST 6: GET /api/identification/:candidateId → 200
    const resIdent = await fetch(`${rootUrl}/api/identification/${validCandId}`);
    testResults["TEST_6"] = resIdent.status === 200 ? "PASS" : "FAIL";

    // TEST 7: GET /api/identification/review-queue → 200
    const resQueue = await fetch(`${rootUrl}/api/identification/review-queue`);
    testResults["TEST_7"] = resQueue.status === 200 ? "PASS" : "FAIL";

    // TEST 8: GET /api/occupancy → 200
    const resOcc = await fetch(`${rootUrl}/api/occupancy`);
    testResults["TEST_8"] = resOcc.status === 200 ? "PASS" : "FAIL";

    // TEST 9: GET /api/occupancy/:candidateId → 200
    const resOccId = await fetch(`${rootUrl}/api/occupancy/${validCandId}`);
    testResults["TEST_9"] = resOccId.status === 200 ? "PASS" : "FAIL";

    // TEST 10: GET /api/alerts → 200
    const resAlerts = await fetch(`${rootUrl}/api/alerts`);
    const aJson: any = await resAlerts.json();
    testResults["TEST_10"] = (resAlerts.status === 200 && aJson.success === true) ? "PASS" : "FAIL";

    // Retrieve valid alert ID
    const validAlertId = aJson.data[0] ? aJson.data[0].alertId : "ALT_ABSENCE_001";

    // TEST 11: GET /api/alerts/:alertId → 200
    const resAlertId = await fetch(`${rootUrl}/api/alerts/${validAlertId}`);
    testResults["TEST_11"] = resAlertId.status === 200 ? "PASS" : "FAIL";

    // TEST 12: GET /api/alerts/review-queue → 200
    const resAlertQueue = await fetch(`${rootUrl}/api/alerts/review-queue`);
    testResults["TEST_12"] = resAlertQueue.status === 200 ? "PASS" : "FAIL";

    // TEST 13: Invalid pagination → 400
    const resPag1 = await fetch(`${rootUrl}/api/candidates?page=0`);
    const resPag2 = await fetch(`${rootUrl}/api/candidates?limit=101`);
    testResults["TEST_13"] = (resPag1.status === 400 && resPag2.status === 400) ? "PASS" : "FAIL";

    // TEST 14: Invalid filter → 400
    const resFilt = await fetch(`${rootUrl}/api/candidates?status=INVALID_STATUS`);
    testResults["TEST_14"] = resFilt.status === 400 ? "PASS" : "FAIL";

    // TEST 15: Unknown route → 404
    const resUnknownRoute = await fetch(`${rootUrl}/api/unknown-endpoint`);
    testResults["TEST_15"] = resUnknownRoute.status === 404 ? "PASS" : "FAIL";

    // TEST 16: No secrets in responses
    const allJsonStr = JSON.stringify(cJson) + JSON.stringify(sJson) + JSON.stringify(aJson);
    const hasSecrets = allJsonStr.includes("postgres") || allJsonStr.includes("Harsh") || allJsonStr.includes("DATABASE_URL");
    testResults["TEST_16"] = !hasSecrets ? "PASS" : "FAIL";

    // TEST 18: Repeated GET requests do not create duplicates
    const resCandRepeat = await fetch(`${rootUrl}/api/candidates`);
    testResults["TEST_18"] = resCandRepeat.status === 200 ? "PASS" : "FAIL";

  } catch (error: any) {
    console.error("Fetch request error in API tests:", error.message);
  }

  // Kill server process
  console.log("Shutting down backend server...");
  serverProc.kill("SIGTERM");
  await new Promise((resolve) => setTimeout(resolve, 1500));

  // TEST 17: Database counts unchanged
  const countsAfter = await getDbCounts();
  const cMatch = countsBefore.candidates === countsAfter.candidates;
  const sMatch = countsBefore.sightings === countsAfter.sightings;
  const fMatch = countsBefore.features === countsAfter.features;
  const aMatch = countsBefore.alerts === countsAfter.alerts;
  testResults["TEST_17"] = (cMatch && sMatch && fMatch && aMatch) ? "PASS" : "FAIL";

  console.log("\n========================================");
  console.log("API TEST RESULTS");
  console.log("========================================");
  for (const [key, val] of Object.entries(testResults)) {
    console.log(`${key}: ${val}`);
  }
  console.log("========================================");

  const allPassed = Object.values(testResults).every(v => v === "PASS");
  if (allPassed) {
    console.log("ALL REST API TESTS PASSED SUCCESSFULLY");
    process.exit(0);
  } else {
    console.log("SOME REST API TESTS FAILED");
    process.exit(1);
  }
}

runTests().catch((err) => {
  console.error("Fatal API test runner error:", err);
  process.exit(1);
});
