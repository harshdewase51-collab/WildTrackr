const API_BASE_URL = "http://localhost:5000/api";

export interface Candidate {
  id: number;
  displayId: string;
  status: string;
  confidence?: number;
  source?: string;
  reviewStatus?: string;
  associatedSightingsCount?: number;
  featureReferencesCount?: number;
  firstSeen?: string | null;
  lastSeen?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Sighting {
  id: number;
  wcsImageId: string;
  fileName: string;
  localPath: string;
  datetime: string | null;
  stationId: string | null;
  location: string | null;
  gpsStatus: string;
  latitude: number | null;
  longitude: number | null;
  source: string | null;
  confidence: number | null;
  reviewStatus: string | null;
  candidateId: string | null;
  identityStatus: string;
}

export interface SimilarityEvidence {
  id: number;
  imageA: string;
  imageB: string;
  cosineSimilarity: number;
  euclideanDistance: number;
  status: string;
}

export interface IdentificationInfo {
  candidateId: string;
  status: string;
  reviewStatus: string | null;
  featureReferences: any[];
  similarityEvidence: SimilarityEvidence[];
}

export interface SpatialSummary {
  candidate_id: string;
  spatial_status: string;
  sighting_count: number;
  unique_station_count: number;
  limitations: string;
}

export interface CandidateOccupancy {
  candidateId: string;
  spatialStatus: string;
  sightingCount: number;
  stationCount: number;
  centroid: { latitude: number; longitude: number } | null;
  occupiedArea: { area_m2: number; area_hectares: number } | null;
  method: string;
  limitations: string;
}

export interface Alert {
  alertId: string;
  alertType: string;
  candidateId: string;
  severity: string;
  status: string;
  confidence: number;
  confidenceBasis: string;
  createdTime: string;
  reason?: string;
  evidence?: any;
}

export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  database: string;
}

async function fetchJson<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${endpoint}`;
  const response = await fetch(url, options);
  if (!response.ok) {
    const errorJson = await response.json().catch(() => ({}));
    throw new Error(errorJson?.error?.message || `HTTP error! status: ${response.status}`);
  }
  return await response.json();
}

export const apiService = {
  getHealth: (): Promise<HealthStatus> => fetchJson<HealthStatus>("/health"),
  
  getCandidates: async (status?: string, page = 1, limit = 20): Promise<{ data: Candidate[]; pagination: any }> => {
    const params = new URLSearchParams({ page: String(page), limit: String(limit) });
    if (status) params.append("status", status);
    const res = await fetchJson<{ success: boolean; data: Candidate[]; pagination: any }>(`/candidates?${params.toString()}`);
    return { data: res.data, pagination: res.pagination };
  },
  
  getCandidateById: async (id: string): Promise<Candidate> => {
    const res = await fetchJson<{ success: boolean; data: Candidate }>(`/candidates/${id}`);
    return res.data;
  },
  
  getSightings: async (filters: {
    candidate_id?: string;
    station_id?: string;
    identity_status?: string;
    start_date?: string;
    end_date?: string;
    page?: number;
    limit?: number;
  } = {}): Promise<{ data: Sighting[]; pagination: any }> => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, val]) => {
      if (val !== undefined && val !== "") {
        params.append(key, String(val));
      }
    });
    const res = await fetchJson<{ success: boolean; data: Sighting[]; pagination: any }>(`/sightings?${params.toString()}`);
    return { data: res.data, pagination: res.pagination };
  },
  
  getSightingById: async (id: string): Promise<Sighting> => {
    const res = await fetchJson<{ success: boolean; data: Sighting }>(`/sightings/${id}`);
    return res.data;
  },
  
  getIdentificationByCandidate: async (id: string): Promise<IdentificationInfo> => {
    const res = await fetchJson<{ success: boolean; data: IdentificationInfo }>(`/identification/${id}`);
    return res.data;
  },
  
  getIdentificationReviewQueue: async (): Promise<SimilarityEvidence[]> => {
    const res = await fetchJson<{ success: boolean; data: SimilarityEvidence[] }>("/identification/review-queue");
    return res.data;
  },
  
  getOccupancySummaries: async (): Promise<SpatialSummary[]> => {
    const res = await fetchJson<{ success: boolean; data: SpatialSummary[] }>("/occupancy");
    return res.data;
  },
  
  getCandidateOccupancy: async (id: string): Promise<CandidateOccupancy> => {
    const res = await fetchJson<{ success: boolean; data: CandidateOccupancy }>(`/occupancy/${id}`);
    return res.data;
  },
  
  getAlerts: async (filters: {
    alert_type?: string;
    severity?: string;
    status?: string;
    candidate_id?: string;
    page?: number;
    limit?: number;
  } = {}): Promise<{ data: Alert[]; pagination: any }> => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, val]) => {
      if (val !== undefined && val !== "") {
        params.append(key, String(val));
      }
    });
    const res = await fetchJson<{ success: boolean; data: Alert[]; pagination: any }>(`/alerts?${params.toString()}`);
    return { data: res.data, pagination: res.pagination };
  },
  
  getAlertById: async (id: string): Promise<Alert> => {
    const res = await fetchJson<{ success: boolean; data: Alert }>(`/alerts/${id}`);
    return res.data;
  },
  
  getAlertReviewQueue: async (): Promise<Alert[]> => {
    const res = await fetchJson<{ success: boolean; data: Alert[] }>("/alerts/review-queue");
    return res.data;
  },
};
