import "dotenv/config";
import express from "express";
import cors from "cors";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "./generated/prisma/client";

import imagesRouter from "./routes/images";
import tigersRouter from "./routes/tigers";
import capturesRouter from "./routes/captures";
import stationsRouter from "./routes/stations";
import candidatesRouter from "./routes/candidates";
import sightingsRouter from "./routes/sightings";
import identificationRouter from "./routes/identification";
import occupancyRouter from "./routes/occupancy";
import alertsRouter from "./routes/alerts";
import sourceRouter from "./routes/source";

const app = express();
const PORT = process.env.PORT || 5000;
const NODE_ENV = process.env.NODE_ENV || "development";

// Database client instantiation
const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

// Structured Request Logger
app.use((req, res, next) => {
  const start = Date.now();
  res.on("finish", () => {
    const duration = Date.now() - start;
    // Strip database URL or credentials if present in log outputs
    const safePath = req.originalUrl.split("?")[0];
    console.log(`[REQUEST] ${req.method} ${safePath} - Status: ${res.statusCode} - Duration: ${duration}ms`);
  });
  next();
});

// Safe CORS Configuration
const corsOptions = {
  origin: process.env.FRONTEND_ORIGIN || "*",
  optionsSuccessStatus: 200
};
app.use(cors(corsOptions));
app.use(express.json());

// Reusable request validation middleware foundation
export const validateBody = (requiredFields: string[]) => {
  return (req: express.Request, res: express.Response, next: express.NextFunction): void => {
    const missing = [];
    for (const field of requiredFields) {
      if (req.body[field] === undefined) {
        missing.push(field);
      }
    }
    if (missing.length > 0) {
      res.status(400).json({
        success: false,
        error: {
          code: "BAD_REQUEST",
          message: `Missing required parameters: ${missing.join(", ")}`
        }
      });
      return;
    }
    next();
  };
};

// GET /api/health with database connection checks
app.get("/api/health", async (req, res): Promise<void> => {
  try {
    // Simulated DB failure for automated testing
    if (req.query.simulateDbFailure === "true") {
      throw new Error("Simulated database connection failure");
    }

    // Verify actual database connection is active
    await prisma.$queryRaw`SELECT 1`;

    res.status(200).json({
      status: "ok",
      service: "wildtrackr-api",
      version: "1.0.0",
      database: "connected"
    });
  } catch (error: any) {
    console.error(`[HEALTHCHECK ERROR] ${error.message}`);
    res.status(500).json({
      status: "error",
      service: "wildtrackr-api",
      version: "1.0.0",
      database: "disconnected"
    });
  }
});

// Test validation route for automated tests
app.post("/api/test-validation", validateBody(["testField"]), (req, res) => {
  res.json({ success: true, received: req.body.testField });
});

// Existing routes
app.use("/api/images", imagesRouter);
app.use("/api/tigers", tigersRouter);
app.use("/api/captures", capturesRouter);
app.use("/api/stations", stationsRouter);

// New Core REST APIs
app.use("/api/candidates", candidatesRouter);
app.use("/api/sightings", sightingsRouter);
app.use("/api/identification", identificationRouter);
app.use("/api/occupancy", occupancyRouter);
app.use("/api/alerts", alertsRouter);
app.use("/api/source", sourceRouter);

// Invalid JSON Body Handler
app.use((err: any, req: express.Request, res: express.Response, next: express.NextFunction): void => {
  if (err instanceof SyntaxError && "status" in err && err.status === 400) {
    res.status(400).json({
      success: false,
      error: {
        code: "BAD_REQUEST",
        message: "Invalid JSON format"
      }
    });
    return;
  }
  next(err);
});

// 404 Route handler
app.use((req, res) => {
  res.status(404).json({
    success: false,
    error: {
      code: "NOT_FOUND",
      message: "Resource not found"
    }
  });
});

// Centralized error handler
app.use((err: any, req: express.Request, res: express.Response, next: express.NextFunction) => {
  console.error(`[UNEXPECTED ERROR] ${err.stack || err.message}`);
  
  // Production mode: never expose stack trace details
  const errorMsg = NODE_ENV === "production" ? "Internal server error" : err.message;
  
  res.status(500).json({
    success: false,
    error: {
      code: "INTERNAL_SERVER_ERROR",
      message: errorMsg
    }
  });
});

app.listen(PORT, () => {
  console.log(`WildTrackr API running at http://localhost:${PORT}`);
});