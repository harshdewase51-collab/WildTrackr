import { Router } from "express";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";
import path from "path";
import fs from "fs";

const router = Router();
const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

let currentSelectedSource: {
  id: string;
  name: string;
  path: string;
  type: string;
  status: string;
} | null = null;

let lastImportStatus: {
  status: string;
  progress?: number;
  importId?: string;
  imagesImported?: number;
  metadataRecords?: number;
  cameraStations?: number;
  duplicates?: number;
  invalid?: number;
  gps?: string;
  error?: string;
} | null = null;

// Restrict source directories to the authorized parent directory
const AUTHORIZED_ROOT = path.resolve(
  process.env.AUTHORIZED_SOURCES_ROOT || path.join(__dirname, "../../../data/external_sources")
);

if (!fs.existsSync(AUTHORIZED_ROOT)) {
  fs.mkdirSync(AUTHORIZED_ROOT, { recursive: true });
}

function getSafeSourcePath(sourceId: string): string {
  if (!sourceId || typeof sourceId !== "string") {
    throw new Error("Invalid source ID format");
  }
  
  // Resolve absolute path and shield against path traversal
  const resolvedPath = path.resolve(AUTHORIZED_ROOT, sourceId);
  if (!resolvedPath.startsWith(AUTHORIZED_ROOT)) {
    throw new Error("Access denied: Path traversal attempt detected");
  }
  
  return resolvedPath;
}

// 1. GET /api/source -> Return current source state and supported source types
router.get("/", (req, res) => {
  res.json({
    success: true,
    data: {
      currentSource: currentSelectedSource,
      supportedTypes: ["External Storage"]
    }
  });
});

// 2. GET /api/source/discover -> Return available authorized storage sources
router.get("/discover", (req, res) => {
  try {
    if (!fs.existsSync(AUTHORIZED_ROOT)) {
      fs.mkdirSync(AUTHORIZED_ROOT, { recursive: true });
    }
    
    const files = fs.readdirSync(AUTHORIZED_ROOT, { withFileTypes: true });
    const sources = files
      .filter(dirent => dirent.isDirectory())
      .map(dirent => {
        const name = dirent.name
          .replace(/_/g, " ")
          .replace(/\b(usb|sd|hdd)\b/gi, (match) => match.toUpperCase())
          .replace(/drive\s+([a-z])\b/gi, (match, letter) => `Drive (${letter.toUpperCase()}:)`);
        
        return {
          id: dirent.name,
          name: name.charAt(0).toUpperCase() + name.slice(1),
          path: path.join(AUTHORIZED_ROOT, dirent.name),
          type: "External Storage",
          status: "Available"
        };
      });
      
    res.json({
      success: true,
      data: sources
    });
  } catch (err: any) {
    res.status(500).json({
      success: false,
      error: {
        code: "DISCOVERY_FAILED",
        message: "Failed to discover available storage sources"
      }
    });
  }
});

// 3. POST /api/source/select -> Select a discovered source
router.post("/select", (req, res): void => {
  try {
    const { sourceId } = req.body;
    if (!sourceId) {
      res.status(400).json({
        success: false,
        error: { code: "BAD_REQUEST", message: "Missing sourceId parameter" }
      });
      return;
    }
    
    const sourcePath = getSafeSourcePath(sourceId);
    if (!fs.existsSync(sourcePath)) {
      res.status(404).json({
        success: false,
        error: { code: "NOT_FOUND", message: "Selected source path does not exist" }
      });
      return;
    }
    
    const displayName = sourceId
      .replace(/_/g, " ")
      .replace(/\b(usb|sd|hdd)\b/gi, (match) => match.toUpperCase())
      .replace(/drive\s+([a-z])\b/gi, (match, letter) => `Drive (${letter.toUpperCase()}:)`);
    
    currentSelectedSource = {
      id: sourceId,
      name: displayName.charAt(0).toUpperCase() + displayName.slice(1),
      path: sourcePath,
      type: "External Storage",
      status: "Connected"
    };
    
    res.json({
      success: true,
      data: currentSelectedSource
    });
  } catch (err: any) {
    res.status(400).json({
      success: false,
      error: {
        code: "INVALID_SOURCE",
        message: err.message.includes("Access denied") ? "Access denied" : "Invalid source selected"
      }
    });
  }
});

// 4. POST /api/source/scan -> Scan the selected source and return real statistics
router.post("/scan", (req, res): void => {
  try {
    if (!currentSelectedSource) {
      res.status(400).json({
        success: false,
        error: { code: "NO_SOURCE_SELECTED", message: "No source is currently selected" }
      });
      return;
    }
    
    const sourcePath = currentSelectedSource.path;
    const manifestFile = path.join(sourcePath, "dataset_manifest.json");
    
    if (!fs.existsSync(manifestFile)) {
      res.status(400).json({
        success: false,
        error: { code: "INVALID_SOURCE", message: "Selected source does not contain dataset_manifest.json metadata" }
      });
      return;
    }
    
    const manifestContent = fs.readFileSync(manifestFile, "utf8");
    let manifest: any;
    try {
      manifest = JSON.parse(manifestContent);
    } catch (parseErr) {
      res.status(400).json({
        success: false,
        error: { code: "INVALID_METADATA", message: "Failed to parse dataset_manifest.json" }
      });
      return;
    }
    
    // Scan directory for all physical files recursively
    const allFiles: string[] = [];
    function scanDir(dir: string) {
      const list = fs.readdirSync(dir);
      for (const file of list) {
        const fullPath = path.join(dir, file);
        const stat = fs.statSync(fullPath);
        if (stat.isDirectory()) {
          scanDir(fullPath);
        } else {
          allFiles.push(fullPath);
        }
      }
    }
    
    scanDir(sourcePath);
    
    const records = manifest.records || [];
    let imagesFound = 0;
    let duplicateFiles = 0;
    let invalidFiles = 0;
    const stations = new Set<string>();
    let gpsAvailable = false;
    const warnings: string[] = [];
    const seenImageIds = new Set<string>();
    
    const imageExtensions = [".jpg", ".jpeg", ".png", ".webp"];
    
    for (const record of records) {
      const recordImageId = record.image_id;
      if (!recordImageId) {
        warnings.push("Record missing image_id parameter");
        continue;
      }
      
      if (seenImageIds.has(recordImageId)) {
        duplicateFiles++;
        warnings.push(`Duplicate metadata record found for image_id: ${recordImageId}`);
      } else {
        seenImageIds.add(recordImageId);
      }
      
      if (record.location) {
        stations.add(record.location);
      }
      
      if (
        record.latitude !== undefined && 
        record.longitude !== undefined && 
        record.latitude !== null && 
        record.longitude !== null
      ) {
        gpsAvailable = true;
      }
      
      const expectedName = record.file_name;
      const physicalFileExists = allFiles.some(f => f.replace(/\\/g, "/").endsWith(expectedName.replace(/\\/g, "/")));
      if (physicalFileExists) {
        imagesFound++;
      } else {
        warnings.push(`Physical image file not found for manifest path: ${expectedName}`);
      }
    }
    
    for (const file of allFiles) {
      const ext = path.extname(file).toLowerCase();
      const isManifest = file.endsWith("dataset_manifest.json");
      if (!imageExtensions.includes(ext) && !isManifest) {
        invalidFiles++;
        warnings.push(`Invalid/unrecognized file found: ${path.basename(file)}`);
      }
    }
    
    res.json({
      success: true,
      data: {
        imagesFound,
        metadataRecords: records.length,
        duplicateFiles,
        invalidFiles,
        unrecognizedFiles: invalidFiles,
        cameraStations: stations.size,
        gpsStatus: gpsAvailable ? "Available" : "Unavailable",
        warnings
      }
    });
  } catch (err: any) {
    res.status(500).json({
      success: false,
      error: { code: "SCAN_FAILED", message: "Failed to scan source directory" }
    });
  }
});

// 5. POST /api/source/import -> Import validated camera-trap data from selected source
router.post("/import", async (req, res): Promise<void> => {
  try {
    if (!currentSelectedSource) {
      res.status(400).json({
        success: false,
        error: { code: "NO_SOURCE_SELECTED", message: "No source is currently selected" }
      });
      return;
    }
    
    const { duplicateOption = "skip" } = req.body;
    const sourcePath = currentSelectedSource.path;
    const manifestFile = path.join(sourcePath, "dataset_manifest.json");
    
    if (!fs.existsSync(manifestFile)) {
      res.status(400).json({
        success: false,
        error: { code: "INVALID_SOURCE", message: "Selected source manifest is missing" }
      });
      return;
    }
    
    const manifest = JSON.parse(fs.readFileSync(manifestFile, "utf8"));
    const records = manifest.records || [];
    
    lastImportStatus = { status: "in_progress", progress: 0 };
    
    const destinationRoot = path.resolve(path.join(__dirname, "../../../data/raw/images"));
    if (!fs.existsSync(destinationRoot)) {
      fs.mkdirSync(destinationRoot, { recursive: true });
    }
    
    const sourceFiles: string[] = [];
    function scanDir(dir: string) {
      const list = fs.readdirSync(dir);
      for (const file of list) {
        const fullPath = path.join(dir, file);
        const stat = fs.statSync(fullPath);
        if (stat.isDirectory()) {
          scanDir(fullPath);
        } else {
          sourceFiles.push(fullPath);
        }
      }
    }
    scanDir(sourcePath);
    
    const runId = `IMP_${Date.now()}`;
    const pr = await prisma.processingRun.create({
      data: {
        runId,
        status: "completed",
        source: currentSelectedSource.name
      }
    });
    
    let imagesImported = 0;
    let duplicatesHandled = 0;
    let invalidFilesCount = 0;
    const stationsImported = new Set<string>();
    let gpsAvailable = false;
    
    for (let i = 0; i < records.length; i++) {
      const record = records[i];
      const wcsImageId = record.image_id;
      const fileName = record.file_name;
      
      const physicalFile = sourceFiles.find(f => f.replace(/\\/g, "/").endsWith(fileName.replace(/\\/g, "/")));
      if (!physicalFile) {
        invalidFilesCount++;
        continue;
      }
      
      const destPath = path.resolve(destinationRoot, fileName);
      if (!destPath.startsWith(destinationRoot)) {
        invalidFilesCount++;
        continue;
      }
      
      const destDir = path.dirname(destPath);
      if (!fs.existsSync(destDir)) {
        fs.mkdirSync(destDir, { recursive: true });
      }
      
      const existingImage = await prisma.image.findUnique({
        where: { wcsImageId }
      });
      
      if (existingImage) {
        duplicatesHandled++;
        if (duplicateOption === "skip") {
          continue;
        }
      }
      
      fs.copyFileSync(physicalFile, destPath);
      
      let cameraStation = null;
      if (record.location) {
        cameraStation = await prisma.cameraStation.upsert({
          where: { stationId: record.location },
          update: {},
          create: {
            stationId: record.location,
            countryCode: record.country_code || "ind",
            location: record.location
          }
        });
        stationsImported.add(record.location);
      }
      
      await prisma.image.upsert({
        where: { wcsImageId },
        update: {
          fileName,
          localPath: destPath.replace(/\\/g, "/"),
          datetime: record.datetime ? new Date(record.datetime) : null,
          status: record.status || "valid",
          source: record.source || currentSelectedSource.name,
          processingRunId: pr.id,
          cameraStationId: cameraStation ? cameraStation.id : null
        },
        create: {
          wcsImageId,
          fileName,
          localPath: destPath.replace(/\\/g, "/"),
          datetime: record.datetime ? new Date(record.datetime) : null,
          status: record.status || "valid",
          source: record.source || currentSelectedSource.name,
          processingRunId: pr.id,
          cameraStationId: cameraStation ? cameraStation.id : null
        }
      });
      
      await prisma.sighting.upsert({
        where: { wcsImageId },
        update: {
          fileName,
          localPath: destPath.replace(/\\/g, "/"),
          datetime: record.datetime ? new Date(record.datetime) : null,
          stationId: record.location,
          gpsStatus: record.latitude !== undefined && record.latitude !== null ? "VALID" : "SPATIAL_DATA_LIMITED",
          latitude: record.latitude !== undefined && record.latitude !== null ? parseFloat(record.latitude) : null,
          longitude: record.longitude !== undefined && record.longitude !== null ? parseFloat(record.longitude) : null,
          source: record.source || currentSelectedSource.name,
          confidence: record.confidence || null,
          reviewStatus: record.review_status || null
        },
        create: {
          wcsImageId,
          fileName,
          localPath: destPath.replace(/\\/g, "/"),
          datetime: record.datetime ? new Date(record.datetime) : null,
          stationId: record.location,
          gpsStatus: record.latitude !== undefined && record.latitude !== null ? "VALID" : "SPATIAL_DATA_LIMITED",
          latitude: record.latitude !== undefined && record.latitude !== null ? parseFloat(record.latitude) : null,
          longitude: record.longitude !== undefined && record.longitude !== null ? parseFloat(record.longitude) : null,
          source: record.source || currentSelectedSource.name,
          confidence: record.confidence || null,
          reviewStatus: record.review_status || null
        }
      });
      
      if (record.latitude !== undefined && record.latitude !== null) {
        gpsAvailable = true;
      }
      
      imagesImported++;
      lastImportStatus = {
        status: "in_progress",
        progress: Math.round(((i + 1) / records.length) * 100)
      };
    }
    
    lastImportStatus = {
      status: "completed",
      importId: runId,
      imagesImported,
      metadataRecords: records.length,
      cameraStations: stationsImported.size,
      duplicates: duplicatesHandled,
      invalid: invalidFilesCount,
      gps: gpsAvailable ? "Available" : "Unavailable"
    };
    
    res.json({
      success: true,
      data: lastImportStatus
    });
  } catch (err: any) {
    lastImportStatus = { status: "failed", error: "Import process encountered a critical error" };
    res.status(500).json({
      success: false,
      error: { code: "IMPORT_FAILED", message: "Import operation failed" }
    });
  }
});

// 6. GET /api/source/status -> Return actual source/import status
router.get("/status", (req, res) => {
  res.json({
    success: true,
    data: lastImportStatus || { status: "idle" }
  });
});

// 7. GET /api/source/history -> Return source/import history from the database
router.get("/history", async (req, res) => {
  try {
    const runs = await prisma.processingRun.findMany({
      where: {
        runId: { startsWith: "IMP_" }
      },
      orderBy: { startedAt: "desc" }
    });
    
    res.json({
      success: true,
      data: runs.map(r => ({
        date: r.startedAt.toISOString().split("T")[0],
        source: r.source || "External Storage",
        type: "External Storage",
        status: "Completed",
        records: `${r.runId}`
      }))
    });
  } catch (err: any) {
    res.status(500).json({
      success: false,
      error: { code: "HISTORY_FAILED", message: "Failed to fetch import history log" }
    });
  }
});

export default router;
