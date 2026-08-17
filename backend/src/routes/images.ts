import { Router } from "express";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const router = Router();

const connectionString = process.env.DATABASE_URL!;

const adapter = new PrismaPg({
  connectionString,
});

const prisma = new PrismaClient({
  adapter,
});

router.get("/", async (_req, res) => {
  try {
    const images = await prisma.image.findMany({
      orderBy: {
        id: "asc",
      },
      take: 20,
    });

    res.json({
      success: true,
      count: images.length,
      data: images,
    });
  } catch (error) {
    console.error(error);

    res.status(500).json({
      success: false,
      message: "Failed to fetch images",
    });
  }
});

export default router;