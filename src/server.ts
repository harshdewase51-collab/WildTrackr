import "dotenv/config";
import express from "express";
import cors from "cors";

import imagesRouter from "./routes/images";
import tigersRouter from "./routes/tigers";

const app = express();

const PORT = 5000;

// Middleware
app.use(cors());
app.use(express.json());

// Health check
app.get("/api/health", (_req, res) => {
  res.json({
    success: true,
    message: "WildTrackr Nagpur API is running",
  });
});

// Images API
app.use("/api/images", imagesRouter);

// Tigers API
app.use("/api/tigers", tigersRouter);

// Start server
app.listen(PORT, () => {
  console.log(`WildTrackr API running at http://localhost:${PORT}`);
});