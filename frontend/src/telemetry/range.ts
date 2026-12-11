import type { TimeRange } from "../stores/scope";
import type { SeriesBucket } from "./types";

/** One range-to-bucket map for every chart that offers 1 h / 6 h / 24 h (Genel durum and Servisler). */
export const bucketFor: Record<TimeRange, SeriesBucket> = { "1h": "1m", "6h": "5m", "24h": "15m" };
export const bucketMs: Record<SeriesBucket, number> = { "1m": 60_000, "5m": 300_000, "15m": 900_000 };
export const rangeMinutes: Record<TimeRange, number> = { "1h": 60, "6h": 360, "24h": 1440 };
