# WildTrackr Nagpur Backend - REST API Core

This directory houses the backend Express.js server and REST API for **WildTrackr Nagpur**.

---

## 1. Installation

Install Node.js dependencies using npm:
```bash
npm install
```

Ensure the Prisma Client is generated:
```bash
npx prisma generate
```

---

## 2. Environment Configuration

Copy the env template file to configure your local credentials:
```bash
cp .env.example .env
```

Ensure the following variables are configured in `.env`:
* `DATABASE_URL`: Connection string to the PostgreSQL database.
* `PORT`: Server port (defaults to `5000`).
* `NODE_ENV`: Mode (`development`, `production`, or `test`).
* `FRONTEND_ORIGIN`: Allowed origins for CORS (defaults to `*`).

---

## 3. Server Start Commands

Start the server in development mode (with hot reloading via `tsx watch`):
```bash
npm run dev
```

Start the server in production mode:
```bash
npm run start
```

---

## 4. REST API Endpoint Reference

### General Conventions
* **Success Format**: All successful responses return a JSON object with `"success": true` and a `"data"` payload.
* **Error Format**: All errors return a JSON object with `"success": false` and an `"error"` object.
  ```json
  {
    "success": false,
    "error": {
      "code": "BAD_REQUEST",
      "message": "Invalid page parameter"
    }
  }
  ```
* **Common Error Codes**:
  * `BAD_REQUEST` (400): Parameter or filter validation failed.
  * `NOT_FOUND` (404): Resource not found.
  * `INTERNAL_SERVER_ERROR` (500): Unexpected server failure.
* **Pagination**: Collection endpoints support `page` and `limit` query parameters.
  * Default: `page=1`, `limit=20`
  * Maximum: `limit=100`
  * Validations: `page >= 1`, `1 <= limit <= 100`. Returns `HTTP 400` on invalid entries.

---

### A. Candidates API

#### `GET /api/candidates`
* **Description**: Returns a paginated list of tiger candidates.
* **Query Parameters**:
  * `page` (optional): Page number (default: `1`).
  * `limit` (optional): Page limit (default: `20`).
  * `status` (optional): Filter by candidate status (`CANDIDATE`, `CONFIRMED`, or `UNIDENTIFIED`).
* **Response Example**:
  ```json
  {
    "success": true,
    "data": [
      {
        "id": 1,
        "displayId": "CANDIDATE_001",
        "status": "CANDIDATE",
        "confidence": 0.85,
        "source": "WCS_DATA",
        "reviewStatus": "PENDING_REVIEW",
        "createdAt": "2026-08-17T08:00:00.000Z",
        "updatedAt": "2026-08-17T08:00:00.000Z"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 10
    }
  }
  ```

#### `GET /api/candidates/:candidateId`
* **Description**: Returns detailed info for a single candidate. Supports displayId (e.g. `CANDIDATE_001`) or database numeric ID.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": {
      "id": 1,
      "displayId": "CANDIDATE_001",
      "status": "CANDIDATE",
      "associatedSightingsCount": 10,
      "featureReferencesCount": 3,
      "firstSeen": "2015-11-20T10:00:00.000Z",
      "lastSeen": "2015-11-25T14:30:00.000Z"
    }
  }
  ```

---

### B. Sightings API

#### `GET /api/sightings`
* **Description**: Returns a paginated list of tiger sightings.
* **Query Parameters**:
  * `page` (optional), `limit` (optional)
  * `candidate_id` (optional): Filter by candidate displayId.
  * `station_id` (optional): Filter by camera trap station ID.
  * `identity_status` (optional): `CANDIDATE` or `UNIDENTIFIED`.
  * `start_date` (optional): ISO date filter.
  * `end_date` (optional): ISO date filter.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": [
      {
        "id": 1,
        "wcsImageId": "WCS_0001",
        "fileName": "image_0001.jpg",
        "stationId": "ST_01",
        "datetime": "2015-11-20T10:00:00.000Z",
        "gpsStatus": "NOT_AVAILABLE",
        "latitude": null,
        "longitude": null,
        "candidate": { "displayId": "CANDIDATE_001" }
      }
    ],
    "pagination": { "page": 1, "limit": 20, "total": 100 }
  }
  ```

#### `GET /api/sightings/:sightingId`
* **Description**: Returns detailed properties for a single sighting (via numeric database ID or string `wcsImageId`).
* **Response Example**:
  ```json
  {
    "success": true,
    "data": {
      "id": 1,
      "wcsImageId": "WCS_0001",
      "fileName": "image_0001.jpg",
      "localPath": "data/raw/wcs_first_500/image_0001.jpg",
      "datetime": "2015-11-20T10:00:00.000Z",
      "stationId": "ST_01",
      "location": null,
      "gpsStatus": "NOT_AVAILABLE",
      "latitude": null,
      "longitude": null,
      "source": "WCS_CAMERA_TRAP",
      "candidateId": "CANDIDATE_001",
      "identityStatus": "CANDIDATE"
    }
  }
  ```

---

### C. Identification APIs

#### `GET /api/identification/:candidateId`
* **Description**: Returns existing feature references and similarity match evidence.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": {
      "candidateId": "CANDIDATE_001",
      "status": "CANDIDATE",
      "reviewStatus": "PENDING_REVIEW",
      "featureReferences": [],
      "similarityEvidence": []
    }
  }
  ```

#### `GET /api/identification/review-queue`
* **Description**: Returns matching pairs flagged for manual validation.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": [
      {
        "id": 1,
        "imageA": "WCS_0001",
        "imageB": "WCS_0002",
        "cosineSimilarity": 0.85,
        "euclideanDistance": 0.12,
        "status": "PENDING_REVIEW"
      }
    ]
  }
  ```

---

### D. Spatial / Occupancy APIs

#### `GET /api/occupancy`
* **Description**: Returns spatial occupancy estimates for all candidates.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": [
      {
        "candidate_id": "CANDIDATE_001",
        "spatial_status": "SPATIAL_DATA_LIMITED",
        "sighting_count": 3,
        "unique_station_count": 2,
        "limitations": "GPS coordinates unavailable"
      }
    ]
  }
  ```

#### `GET /api/occupancy/:candidateId`
* **Description**: Returns detailed spatial occupancy metrics for a single candidate.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": {
      "candidateId": "CANDIDATE_001",
      "spatialStatus": "SPATIAL_DATA_LIMITED",
      "sightingCount": 3,
      "stationCount": 2,
      "centroid": null,
      "occupiedArea": null,
      "method": "GPS_UNAVAILABLE",
      "limitations": "GPS coordinates unavailable"
    }
  }
  ```

---

### E. Alerts API

#### `GET /api/alerts`
* **Description**: Returns a paginated list of system alerts.
* **Query Parameters**:
  * `page` (optional), `limit` (optional)
  * `alert_type` (optional): `PROLONGED_ABSENCE` or `DATA_QUALITY_CHANGE`.
  * `severity` (optional): `INFO`, `WARNING`, or `HIGH`.
  * `status` (optional): `NEW`, `REVIEW_REQUIRED`, `ACKNOWLEDGED`, or `DISMISSED`.
  * `candidate_id` (optional): Filter by candidate ID.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": [
      {
        "alertId": "ALT_05E657D5",
        "alertType": "PROLONGED_ABSENCE",
        "candidateId": "CANDIDATE_001",
        "severity": "WARNING",
        "status": "NEW",
        "confidence": 0.9,
        "confidenceBasis": "Calculated baseline intervals",
        "createdTime": "2026-08-17T08:00:00.000Z"
      }
    ],
    "pagination": { "page": 1, "limit": 20, "total": 45 }
  }
  ```

#### `GET /api/alerts/review-queue`
* **Description**: Returns alerts currently flagged for human review.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": []
  }
  ```

#### `GET /api/alerts/:alertId`
* **Description**: Returns details and evidence for a single alert.
* **Response Example**:
  ```json
  {
    "success": true,
    "data": {
      "alertId": "ALT_05E657D5",
      "type": "PROLONGED_ABSENCE",
      "severity": "WARNING",
      "status": "NEW",
      "candidateId": "CANDIDATE_001",
      "evidence": {
        "candidate_id": "CANDIDATE_001",
        "last_seen_station": "ST_01",
        "last_seen_timestamp": "2015-11-20T10:00:00.000Z",
        "days_absent": 45,
        "absence_threshold_days": 30
      },
      "confidence": 0.9,
      "confidenceBasis": "Calculated baseline intervals",
      "reason": "Candidate CANDIDATE_001 absent for 45 days (limit 30)",
      "timestamps": "2026-08-17T08:00:00.000Z"
    }
  }
  ```

---

## 5. Health Check Endpoint
* **Endpoint**: `GET /api/health`
* **Response Example**:
  ```json
  {
    "status": "ok",
    "service": "wildtrackr-api",
    "version": "1.0.0",
    "database": "connected"
  }
  ```

---

## 6. Test Commands
To execute the automated unit tests verifying the foundation server endpoints, CORS headers, 404/400 validation handlers, DB failure checks, credential leak protections, and database state integrity:
```bash
npm run test
```
