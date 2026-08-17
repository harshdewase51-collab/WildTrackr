import fs from "fs";
import path from "path";
import "dotenv/config";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "./generated/prisma/client";

const adapter = new PrismaPg({
  connectionString: process.env.DATABASE_URL!,
});

const prisma = new PrismaClient({ adapter });

async function main() {
  const manifestPath = path.join(
    __dirname,
    "../../data/metadata/dataset_manifest.json"
  );

  const manifest = JSON.parse(
    fs.readFileSync(manifestPath, "utf8")
  );

  console.log("Records in manifest:", manifest.records.length);

  const run = await prisma.processingRun.upsert({
    where: {
      runId: "WCS-INITIAL-20",
    },
    update: {},
    create: {
      runId: "WCS-INITIAL-20",
      status: "completed",
      source: "WCS Camera Traps",
    },
  });

  const tiger = await prisma.tiger.upsert({
    where: {
      id: 1,
    },
    update: {},
    create: {
      species: "panthera tigris",
      wcsCategory: "154",
    },
  });

  let inserted = 0;

  for (const record of manifest.records) {
    await prisma.image.upsert({
      where: {
        wcsImageId: record.image_id,
      },
      update: {},
      create: {
        wcsImageId: record.image_id,
        fileName: record.file_name,
        localPath: record.local_path,
        datetime: record.datetime
          ? new Date(record.datetime)
          : null,
        width: record.width,
        height: record.height,
        status: record.status,
        source: record.source,
        processingRunId: run.id,
      },
    });

    inserted++;
  }

  console.log("Images inserted:", inserted);
  console.log("Tiger record ready:", tiger.species);
}

main()
  .catch((error) => {
    console.error("SEED ERROR:", error);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });