import { Router } from "express";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const router = Router();

const adapter = new PrismaPg({
  connectionString: process.env.DATABASE_URL!,
});

const prisma = new PrismaClient({
  adapter,
});

router.get("/", async (_req, res) => {
  try {
    const tigers = await prisma.tiger.findMany({
      orderBy: {
        id: "asc",
      },
    });

    res.json({
      success: true,
      count: tigers.length,
      data: tigers,
    });
  } catch (error) {
    console.error(error);

    res.status(500).json({
      success: false,
      message: "Failed to fetch tigers",
    });
  }
});

export default router;