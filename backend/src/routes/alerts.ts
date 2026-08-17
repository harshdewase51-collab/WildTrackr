import { Router } from "express";
import fs from "fs";
import path from "path";

const router = Router();

const ALERTS_PATH = path.join(__dirname, "../../../data/processed/tiger_alerts/alerts.json");
const EVIDENCE_PATH = path.join(__dirname, "../../../data/processed/tiger_alerts/alert_evidence.json");
const QUEUE_PATH = path.join(__dirname, "../../../data/processed/tiger_alerts/alert_review_queue.json");

router.get("/", async (req, res): Promise<void> => {
  try {
    if (!fs.existsSync(ALERTS_PATH)) {
      res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: "Alerts file not found" } });
      return;
    }
    const alerts = JSON.parse(fs.readFileSync(ALERTS_PATH, "utf-8"));

    const page = parseInt(req.query.page as string || "1");
    const limit = parseInt(req.query.limit as string || "20");
    const alert_type = req.query.alert_type as string;
    const severity = req.query.severity as string;
    const status = req.query.status as string;
    const candidate_id = req.query.candidate_id as string;

    if (isNaN(page) || page < 1) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid page parameter" } });
      return;
    }
    if (isNaN(limit) || limit < 1 || limit > 100) {
      res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid limit parameter" } });
      return;
    }

    let filtered = alerts;
    if (alert_type) {
      filtered = filtered.filter((a: any) => a.alert_type === alert_type);
    }
    if (severity) {
      if (!["INFO", "WARNING", "HIGH"].includes(severity.toUpperCase())) {
        res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid severity parameter" } });
        return;
      }
      filtered = filtered.filter((a: any) => a.severity === severity.toUpperCase());
    }
    if (status) {
      if (!["NEW", "REVIEW_REQUIRED", "ACKNOWLEDGED", "DISMISSED"].includes(status.toUpperCase())) {
        res.status(400).json({ success: false, error: { code: "BAD_REQUEST", message: "Invalid status parameter" } });
        return;
      }
      filtered = filtered.filter((a: any) => a.status === status.toUpperCase());
    }
    if (candidate_id) {
      filtered = filtered.filter((a: any) => a.candidate_id === candidate_id);
    }

    const total = filtered.length;
    const paginated = filtered.slice((page - 1) * limit, page * limit);

    res.json({
      success: true,
      data: paginated.map((a: any) => ({
        alertId: a.alert_id,
        alertType: a.alert_type,
        candidateId: a.candidate_id,
        severity: a.severity,
        status: a.status,
        confidence: a.confidence,
        confidenceBasis: a.confidence_basis,
        createdTime: a.generated_at
      })),
      pagination: { page, limit, total }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/review-queue", async (req, res): Promise<void> => {
  try {
    if (!fs.existsSync(QUEUE_PATH)) {
      res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: "Review queue file not found" } });
      return;
    }
    const queue = JSON.parse(fs.readFileSync(QUEUE_PATH, "utf-8"));
    res.json({ success: true, data: queue });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

router.get("/:alertId", async (req, res): Promise<void> => {
  try {
    const { alertId } = req.params;
    if (!fs.existsSync(ALERTS_PATH) || !fs.existsSync(EVIDENCE_PATH)) {
      res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: "Alerts or evidence missing" } });
      return;
    }

    const alerts = JSON.parse(fs.readFileSync(ALERTS_PATH, "utf-8"));
    const evidences = JSON.parse(fs.readFileSync(EVIDENCE_PATH, "utf-8"));

    const alert = alerts.find((a: any) => a.alert_id === alertId);
    if (!alert) {
      res.status(404).json({ success: false, error: { code: "NOT_FOUND", message: "Alert not found" } });
      return;
    }

    const evidence = evidences[alertId] || {};

    res.json({
      success: true,
      data: {
        alertId: alert.alert_id,
        type: alert.alert_type,
        severity: alert.severity,
        status: alert.status,
        candidateId: alert.candidate_id,
        evidence: evidence,
        confidence: alert.confidence,
        confidenceBasis: alert.confidence_basis,
        reason: alert.description,
        timestamps: alert.generated_at
      }
    });
  } catch (error: any) {
    res.status(500).json({ success: false, error: { code: "INTERNAL_SERVER_ERROR", message: error.message } });
  }
});

export default router;
