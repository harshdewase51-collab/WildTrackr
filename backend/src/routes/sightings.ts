import { Router } from "express";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const router = Router();
const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

router.get("/", async (req, res): Promise<void> => {
  try {
    const page = parseInt(req.query.page as string || "1");
    const limit = parseInt(req.query.limit as string || "20");
    const candidate_id = req.query.candidate_id as string;
    const station_id = req.query.station_id as string;
    const identity_status = req.query.identity_status as string;
    const start_date = req.query.start_date as string;
    const end_date = req.query.end_date as string;

    if (isNaN(page) || page < 1) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid page parameter" } });
      return;
    }
    if (isNaN(limit) || limit < 1 || limit > 100) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid limit parameter" } });
      return;
    }

    const where: any = {};
    if (candidate_id) {
      where.candidate = { displayId: candidate_id };
    }
    if (station_id) {
      where.stationId = station_id;
    }
    if (identity_status) {
      if (identity_status === "UNIDENTIFIED") {
        where.candidateId = null;
      } else if (identity_status === "CANDIDATE") {
        where.candidateId = { not: null };
      } else {
        res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid identity_status filter" } });
        return;
      }
    }
    if (start_date || end_date) {
      where.datetime = {};
      if (start_date) {
        const d = new Date(start_date);
        if (isNaN(d.getTime())) {
          res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid start_date" } });
          return;
        }
        where.datetime.gte = d;
      }
      if (end_date) {
        const d = new Date(end_date);
        if (isNaN(d.getTime())) {
          res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid end_date" } });
          return;
        }
        where.datetime.lte = d;
      }
    }

    const total = await prisma.sighting.count({ where });
    const sightings = await prisma.sighting.findMany({
      where,
      orderBy: { id: "asc" },
      skip: (page - 1) * limit,
      take: limit,
      include: {
        candidate: { select: { displayId: true } }
      }
    });

    res.json({
      success: true,
      data: sightings,
      pagination: { page, limit, total }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/:sightingId", async (req, res): Promise<void> => {
  try {
    const { sightingId } = req.params;
    const isNumeric = /^\d+$/.test(sightingId);
    
    const sighting = await prisma.sighting.findFirst({
      where: isNumeric ? { id: parseInt(sightingId) } : { wcsImageId: sightingId },
      include: {
        candidate: { select: { displayId: true } }
      }
    });

    if (!sighting) {
      res.status(404).json({ success: false, error: { code: "NOT_FOUND", message: "Sighting not found" } });
      return;
    }

    res.json({
      success: true,
      data: {
        id: sighting.id,
        wcsImageId: sighting.wcsImageId,
        fileName: sighting.fileName,
        localPath: sighting.localPath,
        datetime: sighting.datetime,
        stationId: sighting.stationId,
        location: sighting.location,
        gpsStatus: sighting.gpsStatus,
        latitude: sighting.latitude,
        longitude: sighting.longitude,
        source: sighting.source,
        confidence: sighting.confidence,
        reviewStatus: sighting.reviewStatus,
        candidateId: sighting.candidate?.displayId || null,
        identityStatus: sighting.candidateId ? "CANDIDATE" : "UNIDENTIFIED"
      }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

export default router;
