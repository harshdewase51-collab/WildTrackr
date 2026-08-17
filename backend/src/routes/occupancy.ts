import { Router } from "express";
import fs from "fs";
import path from "path";

const router = Router();

const SUMM_PATH = path.join(__dirname, "../../../data/processed/tiger_occupancy/candidate_spatial_summary.json");
const CENTS_PATH = path.join(__dirname, "../../../data/processed/tiger_occupancy/activity_centroids.json");
const AREAS_PATH = path.join(__dirname, "../../../data/processed/tiger_occupancy/occupied_areas.json");

router.get("/", async (req, res): Promise<void> => {
  try {
    if (!fs.existsSync(SUMM_PATH)) {
      res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: "Spatial summary not found" } });
      return;
    }
    const data = JSON.parse(fs.readFileSync(SUMM_PATH, "utf-8"));
    res.json({ success: true, data });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/:candidateId", async (req, res): Promise<void> => {
  try {
    const { candidateId } = req.params;

    if (!fs.existsSync(SUMM_PATH) || !fs.existsSync(CENTS_PATH) || !fs.existsSync(AREAS_PATH)) {
      res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: "Occupancy assets missing" } });
      return;
    }

    const summaries = JSON.parse(fs.readFileSync(SUMM_PATH, "utf-8"));
    const centroids = JSON.parse(fs.readFileSync(CENTS_PATH, "utf-8"));
    const areas = JSON.parse(fs.readFileSync(AREAS_PATH, "utf-8"));

    const summary = summaries.find((s: any) => s.candidate_id === candidateId);
    if (!summary) {
      res.status(404).json({ success: false, error: { code: "NOT_FOUND", message: "Candidate occupancy not found" } });
      return;
    }

    const centroid = centroids.find((c: any) => c.candidate_id === candidateId);
    const area = areas.find((a: any) => a.candidate_id === candidateId);

    res.json({
      success: true,
      data: {
        candidateId: summary.candidate_id,
        spatialStatus: summary.spatial_status,
        sightingCount: summary.sighting_count,
        stationCount: summary.unique_station_count,
        centroid: centroid ? { latitude: centroid.latitude, longitude: centroid.longitude } : null,
        occupiedArea: area ? { area_m2: area.area_m2, area_hectares: area.area_hectares } : null,
        method: area ? area.method : "GPS_UNAVAILABLE",
        limitations: summary.limitations
      }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

export default router;
