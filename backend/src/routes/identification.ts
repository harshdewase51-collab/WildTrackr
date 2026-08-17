import { Router } from "express";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const router = Router();
const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

router.get("/review-queue", async (req, res): Promise<void> => {
  try {
    const queue = await prisma.similarityEvidence.findMany({
      where: { status: "PENDING_REVIEW" },
      orderBy: { id: "asc" }
    });
    res.json({ success: true, data: queue });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/:candidateId", async (req, res): Promise<void> => {
  try {
    const { candidateId } = req.params;
    
    // Find candidate displayId
    const isNumeric = /^\d+$/.test(candidateId);
    const candidate = await prisma.tigerCandidate.findFirst({
      where: isNumeric ? { id: parseInt(candidateId) } : { displayId: candidateId }
    });

    if (!candidate) {
      res.status(404).json({ success: false, error: { code: "NOT_FOUND", message: "Candidate not found" } });
      return;
    }

    // Get candidate sightings to find wcsImageIds
    const sightings = await prisma.sighting.findMany({
      where: { candidateId: candidate.id },
      select: { wcsImageId: true, id: true }
    });
    const imgIds = sightings.map(s => s.wcsImageId);
    const sightDbIds = sightings.map(s => s.id);

    // Get feature references
    const features = await prisma.featureReference.findMany({
      where: { sightingId: { in: sightDbIds } }
    });

    // Get similarity evidence where either imageA or imageB is in candidate's images
    const evidence = await prisma.similarityEvidence.findMany({
      where: {
        OR: [
          { imageA: { in: imgIds } },
          { imageB: { in: imgIds } }
        ]
      }
    });

    res.json({
      success: true,
      data: {
        candidateId: candidate.displayId,
        status: candidate.status,
        reviewStatus: candidate.reviewStatus,
        featureReferences: features,
        similarityEvidence: evidence
      }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

export default router;
