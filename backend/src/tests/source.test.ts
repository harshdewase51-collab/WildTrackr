import { spawn } from "child_process";
import fs from "fs";
import path from "path";
import pg from "pg";

const DB_URL = process.env.DATABASE_URL || "postgresql://postgres:Harsh%40123@localhost:5432/wildtrackr_nagpur";
const TEST_PORT = "5004";

const AUTHORIZED_ROOT = path.resolve(path.join(__dirname, "../../../data/external_sources"));
const APP_RAW_ROOT = path.resolve(path.join(__dirname, "../../../data/raw/images"));

// Test folders paths
const validSourcePath = path.join(AUTHORIZED_ROOT, "test_usb_drive");
const emptySourcePath = path.join(AUTHORIZED_ROOT, "test_empty_source");
const invalidFilesSourcePath = path.join(AUTHORIZED_ROOT, "test_invalid_files");

async function getDbCounts() {
  const pool = new pg.Pool({ connectionString: DB_URL });
  const client = await pool.connect();
  
  const cRes = await client.query('SELECT COUNT(*) FROM "TigerCandidate"');
  const sRes = await client.query('SELECT COUNT(*) FROM "Sighting"');
  const imgRes = await client.query('SELECT COUNT(*) FROM "Image"');
  const runRes = await client.query('SELECT COUNT(*) FROM "ProcessingRun"');
  
  client.release();
  await pool.end();
  
  return {
    candidates: parseInt(cRes.rows[0].count),
    sightings: parseInt(sRes.rows[0].count),
    images: parseInt(imgRes.rows[0].count),
    runs: parseInt(runRes.rows[0].count)
  };
}

function setupTestDirectories() {
  // Ensure storage directories exist
  if (!fs.existsSync(AUTHORIZED_ROOT)) {
    fs.mkdirSync(AUTHORIZED_ROOT, { recursive: true });
  }
  
  // 1. Valid storage source setup
  if (fs.existsSync(validSourcePath)) {
    fs.rmSync(validSourcePath, { recursive: true, force: true });
  }
  fs.mkdirSync(validSourcePath, { recursive: true });
  fs.mkdirSync(path.join(validSourcePath, "cam_01"), { recursive: true });
  
  // Write dummy image files
  fs.writeFileSync(path.join(validSourcePath, "cam_01/img_01.jpg"), "dummy JPG image A");
  fs.writeFileSync(path.join(validSourcePath, "cam_01/img_02.jpg"), "dummy JPG image B");
  
  // Write valid manifest
  fs.writeFileSync(
    path.join(validSourcePath, "dataset_manifest.json"),
    JSON.stringify({
      dataset: "USB Test Source",
      records: [
        {
          image_id: "test-uuid-source-1",
          file_name: "cam_01/img_01.jpg",
          local_path: "data/raw/images/cam_01/img_01.jpg",
          datetime: "2026-08-17 12:00:00",
          location: "ST_TEST_01",
          country_code: "ind",
          status: "valid",
          source: "USB Test Source"
        },
        {
          image_id: "test-uuid-source-2",
          file_name: "cam_01/img_02.jpg",
          local_path: "data/raw/images/cam_01/img_02.jpg",
          datetime: "2026-08-17 12:05:00",
          location: "ST_TEST_01",
          latitude: 21.1458,
          longitude: 79.0882,
          country_code: "ind",
          status: "valid",
          source: "USB Test Source"
        }
      ]
    }, null, 2)
  );
  
  // 2. Empty source setup (manifest exists, but no records/files)
  if (fs.existsSync(emptySourcePath)) {
    fs.rmSync(emptySourcePath, { recursive: true, force: true });
  }
  fs.mkdirSync(emptySourcePath, { recursive: true });
  fs.writeFileSync(
    path.join(emptySourcePath, "dataset_manifest.json"),
    JSON.stringify({
      dataset: "Empty Test Source",
      records: []
    })
  );
  
  // 3. Source with invalid unrecognized files
  if (fs.existsSync(invalidFilesSourcePath)) {
    fs.rmSync(invalidFilesSourcePath, { recursive: true, force: true });
  }
  fs.mkdirSync(invalidFilesSourcePath, { recursive: true });
  fs.mkdirSync(path.join(invalidFilesSourcePath, "cam_02"), { recursive: true });
  fs.writeFileSync(path.join(invalidFilesSourcePath, "cam_02/img_03.jpg"), "dummy JPG image C");
  fs.writeFileSync(path.join(invalidFilesSourcePath, "cam_02/invalid.txt"), "unrecognized text file");
  fs.writeFileSync(path.join(invalidFilesSourcePath, "cam_02/temp.log"), "invalid log file");
  fs.writeFileSync(
    path.join(invalidFilesSourcePath, "dataset_manifest.json"),
    JSON.stringify({
      dataset: "Invalid Files Source",
      records: [
        {
          image_id: "test-uuid-source-3",
          file_name: "cam_02/img_03.jpg",
          local_path: "data/raw/images/cam_02/img_03.jpg",
          datetime: "2026-08-17 12:10:00",
          location: "ST_TEST_02",
          country_code: "ind",
          status: "valid",
          source: "Invalid Files Source"
        }
      ]
    })
  );
}

function cleanupTestDirectories() {
  // Clean up source directories
  fs.rmSync(validSourcePath, { recursive: true, force: true });
  fs.rmSync(emptySourcePath, { recursive: true, force: true });
  fs.rmSync(invalidFilesSourcePath, { recursive: true, force: true });
  
  // Clean up imported test files from application raw location
  const importedFile1 = path.join(APP_RAW_ROOT, "cam_01/img_01.jpg");
  const importedFile2 = path.join(APP_RAW_ROOT, "cam_01/img_02.jpg");
  const importedFile3 = path.join(APP_RAW_ROOT, "cam_02/img_03.jpg");
  
  if (fs.existsSync(importedFile1)) fs.unlinkSync(importedFile1);
  if (fs.existsSync(importedFile2)) fs.unlinkSync(importedFile2);
  if (fs.existsSync(importedFile3)) fs.unlinkSync(importedFile3);
  
  // Remove empty directories if any
  const dir1 = path.join(APP_RAW_ROOT, "cam_01");
  const dir2 = path.join(APP_RAW_ROOT, "cam_02");
  if (fs.existsSync(dir1) && fs.readdirSync(dir1).length === 0) fs.rmdirSync(dir1);
  if (fs.existsSync(dir2) && fs.readdirSync(dir2).length === 0) fs.rmdirSync(dir2);
}

async function runTests() {
  console.log("========================================");
  console.log("WildTrackr - Phase 9 Ingestion Unit Tests");
  console.log("========================================");

  // Setup mock devices
  setupTestDirectories();
  
  const countsBefore = await getDbCounts();

  // Spawn backend server
  console.log(`Starting test backend server on port ${TEST_PORT}...`);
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
    DISCOVERY: "FAIL",
    INVALID_SOURCE: "FAIL",
    TRAVERSAL_PREVENTION: "FAIL",
    SOURCE_SELECTION: "FAIL",
    SOURCE_SCAN: "FAIL",
    SCAN_EMPTY: "FAIL",
    SCAN_INVALID_FILES: "FAIL",
    DATA_IMPORT: "FAIL",
    DUPLICATE_HANDLING: "FAIL",
    IMPORT_HISTORY: "FAIL",
    IMPORT_STATUS: "FAIL",
    HEALTH_REGRESSION: "FAIL"
  };

  try {
    const rootUrl = `http://localhost:${TEST_PORT}`;

    // 1. DISCOVERY: GET /api/source/discover
    const resDisc = await fetch(`${rootUrl}/api/source/discover`);
    const discJson: any = await resDisc.json();
    if (resDisc.status === 200 && Array.isArray(discJson.data) && discJson.data.length >= 3) {
      testResults["DISCOVERY"] = "PASS";
    }

    // 2. INVALID_SOURCE: Select non-existent directory -> 404
    const resSelErr = await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "non_existent_folder_abc" })
    });
    if (resSelErr.status === 404) {
      testResults["INVALID_SOURCE"] = "PASS";
    }

    // 3. TRAVERSAL_PREVENTION: Pass path traversal input -> 400
    const resTraverse = await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "../../../backend" })
    });
    if (resTraverse.status === 400) {
      const errJson = await resTraverse.json();
      if (errJson.error.message.includes("Access denied")) {
        testResults["TRAVERSAL_PREVENTION"] = "PASS";
      }
    }

    // 4. SOURCE_SELECTION: Select valid directory -> 200
    const resSel = await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "test_usb_drive" })
    });
    const selJson: any = await resSel.json();
    if (resSel.status === 200 && selJson.success === true && selJson.data.id === "test_usb_drive") {
      testResults["SOURCE_SELECTION"] = "PASS";
    }

    // 5. SOURCE_SCAN: Scan the valid storage source
    const resScan = await fetch(`${rootUrl}/api/source/scan`, { method: "POST" });
    const scanJson: any = await resScan.json();
    if (
      resScan.status === 200 && 
      scanJson.data.imagesFound === 2
    ) {
      testResults["SOURCE_SCAN"] = "PASS";
    }

    // 6. SCAN_EMPTY: Select and scan empty source
    await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "test_empty_source" })
    });
    const resScanEmpty = await fetch(`${rootUrl}/api/source/scan`, { method: "POST" });
    const scanEmptyJson: any = await resScanEmpty.json();
    if (resScanEmpty.status === 200 && scanEmptyJson.data.imagesFound === 0 && scanEmptyJson.data.metadataRecords === 0) {
      testResults["SCAN_EMPTY"] = "PASS";
    }

    // 7. SCAN_INVALID_FILES: Scan source with unrecognized/invalid files
    await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "test_invalid_files" })
    });
    const resScanInv = await fetch(`${rootUrl}/api/source/scan`, { method: "POST" });
    const scanInvJson: any = await resScanInv.json();
    if (resScanInv.status === 200 && scanInvJson.data.unrecognizedFiles === 2 && scanInvJson.data.imagesFound === 1) {
      testResults["SCAN_INVALID_FILES"] = "PASS";
    }

    // Re-select valid USB drive for Ingestion
    await fetch(`${rootUrl}/api/source/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sourceId: "test_usb_drive" })
    });

    // 8. DATA_IMPORT: Import valid data
    const resImport = await fetch(`${rootUrl}/api/source/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ duplicateOption: "skip" })
    });
    const importJson: any = await resImport.json();
    if (
      resImport.status === 200 && 
      importJson.data.status === "completed" && 
      importJson.data.imagesImported === 2
    ) {
      // Verify files copied to controlled raw location
      const file1Copied = fs.existsSync(path.join(APP_RAW_ROOT, "cam_01/img_01.jpg"));
      const file2Copied = fs.existsSync(path.join(APP_RAW_ROOT, "cam_01/img_02.jpg"));
      
      if (file1Copied && file2Copied) {
        testResults["DATA_IMPORT"] = "PASS";
      }
    }

    // 9. DUPLICATE_HANDLING: Re-import and skip
    const resImportDup = await fetch(`${rootUrl}/api/source/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ duplicateOption: "skip" })
    });
    const dupJson: any = await resImportDup.json();
    if (resImportDup.status === 200 && dupJson.data.duplicates === 2 && dupJson.data.imagesImported === 0) {
      testResults["DUPLICATE_HANDLING"] = "PASS";
    }

    // 10. IMPORT_STATUS: GET /api/source/status
    const resStatus = await fetch(`${rootUrl}/api/source/status`);
    const statusJson: any = await resStatus.json();
    if (resStatus.status === 200 && statusJson.data.status === "completed" && statusJson.data.imagesImported === 0) {
      testResults["IMPORT_STATUS"] = "PASS";
    }

    // 11. IMPORT_HISTORY: GET /api/source/history
    const resHist = await fetch(`${rootUrl}/api/source/history`);
    const histJson: any = await resHist.json();
    if (resHist.status === 200 && Array.isArray(histJson.data) && histJson.data.length > 0) {
      testResults["IMPORT_HISTORY"] = "PASS";
    }

    // 12. HEALTH_REGRESSION: GET /api/health works
    const resHealth = await fetch(`${rootUrl}/api/health`);
    if (resHealth.status === 200) {
      testResults["HEALTH_REGRESSION"] = "PASS";
    }

  } catch (error: any) {
    console.error("Test execution encountered fetch error:", error.message);
  }

  // Shut down server
  console.log("Shutting down test backend server...");
  serverProc.kill("SIGTERM");
  await new Promise((resolve) => setTimeout(resolve, 1500));

  // Verify database record counts increased by correct number
  const countsAfter = await getDbCounts();
  const dbWriteValid = (
    countsAfter.images === countsBefore.images + 2 && 
    countsAfter.sightings === countsBefore.sightings + 2 &&
    countsAfter.runs >= countsBefore.runs + 1
  );

  if (!dbWriteValid) {
    console.warn("WARNING: Database records were not correctly imported or verify check failed.");
    testResults["DATA_IMPORT"] = "FAIL";
  }

  // Clean up database additions for test isolation
  const pool = new pg.Pool({ connectionString: DB_URL });
  const client = await pool.connect();
  await client.query('DELETE FROM "Sighting" WHERE "wcsImageId" IN (\'test-uuid-source-1\', \'test-uuid-source-2\', \'test-uuid-source-3\')');
  await client.query('DELETE FROM "Image" WHERE "wcsImageId" IN (\'test-uuid-source-1\', \'test-uuid-source-2\', \'test-uuid-source-3\')');
  await client.query('DELETE FROM "ProcessingRun" WHERE "runId" LIKE \'IMP_%\'');
  await client.query('DELETE FROM "CameraStation" WHERE "stationId" IN (\'ST_TEST_01\', \'ST_TEST_02\')');
  client.release();
  await pool.end();

  // Clean files
  cleanupTestDirectories();

  console.log("\n========================================");
  console.log("INGESTION TEST RESULTS");
  console.log("========================================");
  for (const [key, val] of Object.entries(testResults)) {
    console.log(`${key}: ${val}`);
  }
  console.log("========================================");

  const allPassed = Object.values(testResults).every(v => v === "PASS");
  if (allPassed) {
    console.log("ALL SOURCE INGESTION TESTS PASSED");
    process.exit(0);
  } else {
    console.log("SOME SOURCE INGESTION TESTS FAILED");
    process.exit(1);
  }
}

runTests().catch((err) => {
  console.error("Fatal test runner crash:", err);
  process.exit(1);
});
