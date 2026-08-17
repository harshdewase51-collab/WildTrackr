import fs from "fs";
import path from "path";
import "dotenv/config";

import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "./generated/prisma/client";

const DATABASE_URL = process.env.DATABASE_URL;

if (!DATABASE_URL) {
  throw new Error("DATABASE_URL not found in .env");
}

const adapter = new PrismaPg({
  connectionString: DATABASE_URL,
});

const prisma = new PrismaClient({
  adapter,
});

const MANIFEST_PATH = path.resolve(
  process.cwd(),
  "../data/metadata/dataset_manifest.json"
);

function cleanJson(text: string): string {
  return text
    .replace(/\bNaN\b/g, "null")
    .replace(/\bInfinity\b/g, "null")
    .replace(/\b-Infinity\b/g, "null");
}

function getDate(value: unknown): Date | null {
  if (
    value === null ||
    value === undefined ||
    value === "" ||
    value === "NaN"
  ) {
    return null;
  }

  const date = new Date(String(value));

  return Number.isNaN(date.getTime()) ? null : date;
}

function getNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === "") {
    return null;
  }

  const number = Number(value);

  return Number.isFinite(number) ? Math.trunc(number) : null;
}

async function main() {
  console.log("================================");
  console.log("WILDTRACKR NAGPUR - WCS SEED");
  console.log("================================");

  console.log("\nReading manifest...");

  if (!fs.existsSync(MANIFEST_PATH)) {
    throw new Error(`Manifest not found: ${MANIFEST_PATH}`);
  }

  const rawData = fs.readFileSync(MANIFEST_PATH, "utf8");

  const cleanedData = cleanJson(rawData);

  const manifest = JSON.parse(cleanedData);

  console.log("Manifest records:", manifest.records.length);

  // ----------------------------------------
  // PROCESSING RUN
  // ----------------------------------------

  const processingRun = await prisma.processingRun.upsert({
    where: {
      runId: "WCS-INITIAL-20",
    },

    update: {
      status: "completed",
      source: "WCS Camera Traps",
    },

    create: {
      runId: "WCS-INITIAL-20",
      status: "completed",
      source: "WCS Camera Traps",
    },
  });

  console.log("Processing run created/verified.");

  // ----------------------------------------
  // TIGER
  // ----------------------------------------

  const tiger = await prisma.tiger.upsert({
    where: {
      id: 1,
    },

    update: {
      species: "panthera tigris",
      wcsCategory: "154",
    },

    create: {
      species: "panthera tigris",
      wcsCategory: "154",
    },
  });

  console.log("Tiger record created/verified.");

  // ----------------------------------------
  // IMAGES
  // ----------------------------------------

  let savedImages = 0;
  let skippedImages = 0;

  for (const record of manifest.records) {
    const imageId = getNumber(record.image_id);

    if (imageId === null) {
      console.log("Skipping record with invalid image_id.");
      skippedImages++;
      continue;
    }

    const image = await prisma.image.upsert({
      where: {
        wcsImageId: imageId,
      },

      update: {
        fileName: String(record.file_name ?? ""),
        localPath: String(record.local_path ?? ""),
        datetime: getDate(record.datetime),
        width: getNumber(record.width),
        height: getNumber(record.height),
        status: String(record.status ?? "unknown"),
        source: String(record.source ?? "WCS Camera Traps"),
        processingRunId: processingRun.id,
      },

      create: {
        wcsImageId: imageId,
        fileName: String(record.file_name ?? ""),
        localPath: String(record.local_path ?? ""),
        datetime: getDate(record.datetime),
        width: getNumber(record.width),
        height: getNumber(record.height),
        status: String(record.status ?? "unknown"),
        source: String(record.source ?? "WCS Camera Traps"),
        processingRunId: processingRun.id,
      },
    });

    savedImages++;

    console.log(
      `[${savedImages}/${manifest.records.length}] ${image.fileName}`
    );
  }

  console.log("\n================================");
  console.log("WCS SEED COMPLETE");
  console.log("================================");

  console.log("Manifest records :", manifest.records.length);
  console.log("Images saved     :", savedImages);
  console.log("Images skipped   :", skippedImages);
  console.log("Tiger            :", tiger.species);

  console.log("================================");
}

main()
  .catch((error) => {
    console.error("\nWCS SEED ERROR:");
    console.error(error);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });