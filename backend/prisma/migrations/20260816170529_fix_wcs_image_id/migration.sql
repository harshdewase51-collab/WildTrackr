/*
  Warnings:

  - Made the column `wcsImageId` on table `Image` required. This step will fail if there are existing NULL values in that column.

*/
-- AlterTable
ALTER TABLE "Image" ALTER COLUMN "wcsImageId" SET NOT NULL,
ALTER COLUMN "wcsImageId" SET DATA TYPE TEXT;
