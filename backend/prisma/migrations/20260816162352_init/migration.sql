-- CreateTable
CREATE TABLE "ProcessingRun" (
    "id" SERIAL NOT NULL,
    "runId" TEXT NOT NULL,
    "startedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "status" TEXT NOT NULL,
    "source" TEXT,

    CONSTRAINT "ProcessingRun_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CameraStation" (
    "id" SERIAL NOT NULL,
    "stationId" TEXT NOT NULL,
    "countryCode" TEXT,
    "location" TEXT,

    CONSTRAINT "CameraStation_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Image" (
    "id" SERIAL NOT NULL,
    "wcsImageId" INTEGER,
    "fileName" TEXT NOT NULL,
    "localPath" TEXT NOT NULL,
    "datetime" TIMESTAMP(3),
    "width" INTEGER,
    "height" INTEGER,
    "status" TEXT NOT NULL,
    "source" TEXT NOT NULL,
    "processingRunId" INTEGER,
    "cameraStationId" INTEGER,

    CONSTRAINT "Image_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Tiger" (
    "id" SERIAL NOT NULL,
    "wcsCategory" TEXT,
    "species" TEXT NOT NULL,

    CONSTRAINT "Tiger_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Capture" (
    "id" SERIAL NOT NULL,
    "imageId" INTEGER NOT NULL,
    "tigerId" INTEGER NOT NULL,

    CONSTRAINT "Capture_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Review" (
    "id" SERIAL NOT NULL,
    "imageId" INTEGER NOT NULL,
    "reviewer" TEXT,
    "decision" TEXT NOT NULL,
    "notes" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Review_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SurveyEffort" (
    "id" SERIAL NOT NULL,
    "stationId" TEXT NOT NULL,
    "startTime" TIMESTAMP(3),
    "endTime" TIMESTAMP(3),
    "description" TEXT,

    CONSTRAINT "SurveyEffort_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Alert" (
    "id" SERIAL NOT NULL,
    "type" TEXT NOT NULL,
    "message" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "status" TEXT NOT NULL,

    CONSTRAINT "Alert_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "ProcessingRun_runId_key" ON "ProcessingRun"("runId");

-- CreateIndex
CREATE UNIQUE INDEX "CameraStation_stationId_key" ON "CameraStation"("stationId");

-- CreateIndex
CREATE UNIQUE INDEX "Image_wcsImageId_key" ON "Image"("wcsImageId");

-- AddForeignKey
ALTER TABLE "Image" ADD CONSTRAINT "Image_processingRunId_fkey" FOREIGN KEY ("processingRunId") REFERENCES "ProcessingRun"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Image" ADD CONSTRAINT "Image_cameraStationId_fkey" FOREIGN KEY ("cameraStationId") REFERENCES "CameraStation"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Capture" ADD CONSTRAINT "Capture_imageId_fkey" FOREIGN KEY ("imageId") REFERENCES "Image"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Capture" ADD CONSTRAINT "Capture_tigerId_fkey" FOREIGN KEY ("tigerId") REFERENCES "Tiger"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Review" ADD CONSTRAINT "Review_imageId_fkey" FOREIGN KEY ("imageId") REFERENCES "Image"("id") ON DELETE RESTRICT ON UPDATE CASCADE;
