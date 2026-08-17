import { Router } from "express";
import fs from "fs";
import path from "path";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const router = Router();
const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

const BASELINE_PATH = path.join(__dirname, "../../../data/processed/tiger_alerts/historical_baseline.json");

router.get("/", async (req, res): Promise<void> => {
  try {
    const page = parseInt(req.query.page as string || "1");
    const limit = parseInt(req.query.limit as string || "20");
    const status = req.query.status as string;

    if (isNaN(page) || page < 1) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid page parameter" } });
      return;
    }
    if (isNaN(limit) || limit < 1 || limit > 100) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid limit parameter" } });
      return;
    }

    const where: any = {};
    if (status) {
      if (!["CANDIDATE", "CONFIRMED", "UNIDENTIFIED"].includes(status.toUpperCase())) {
        res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid status filter" } });
        return;
      }
      where.status = status.toUpperCase();
    }

    const total = await prisma.tigerCandidate.count({ where });
    const candidates = await prisma.tigerCandidate.findMany({
      where,
      orderBy: { id: "asc" },
      skip: (page - 1) * limit,
      take: limit
    });

    res.json({
      success: true,
      data: candidates,
      pagination: { page, limit, total }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/:candidateId", async (req, res): Promise<void> => {
  try {
    const { candidateId } = req.params;
    
    // Find candidate by displayId or numeric ID
    const isNumeric = /^\d+$/.test(candidateId);
    const candidate = await prisma.tigerCandidate.findFirst({
      where: isNumeric ? { id: parseInt(candidateId) } : { displayId: candidateId },
      include: {
        _count: {
          select: { sightings: true, auditRecords: true }
        }
      }
    });

    if (!candidate) {
      res.status(404).json({ success: false, error: { code: "NOT_FOUND", message: "Candidate not found" } });
      return;
    }

    // Extract first_seen and last_seen from historical_baseline.json if exists
    let first_seen = null;
    let last_seen = null;
    if (fs.existsSync(BASELINE_PATH)) {
      const baseline = JSON.parse(fs.readFileSync(BASELINE_PATH, "utf-8"));
      const candBase = baseline.find((c: any) => c.candidate_id === candidate.displayId);
      if (candBase) {
        first_seen = candBase.first_seen;
        last_seen = candBase.last_seen;
      }
    }

    // Retrieve feature references count
    const sightingsIds = await prisma.sighting.findMany({
      where: { candidateId: candidate.id },
      select: { id: true }
    });
    const ids = sightingsIds.map(s => s.id);
    const featureCount = await prisma.featureReference.count({
      where: { sightingId: { in: ids } }
    });

    res.json({
      success: true,
      data: {
        id: candidate.id,
        displayId: candidate.displayId,
        status: candidate.status,
        associatedSightingsCount: candidate._count.sightings,
        featureReferencesCount: featureCount,
        firstSeen: first_seen,
        lastSeen: last_seen,
        createdAt: candidate.createdAt,
        updatedAt: candidate.updatedAt
      }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

export default router;
