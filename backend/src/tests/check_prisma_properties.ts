import "dotenv/config";
import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "../generated/prisma/client";

const connectionString = process.env.DATABASE_URL!;
const adapter = new PrismaPg({ connectionString });
const prisma = new PrismaClient({ adapter });

console.log("Prisma instance properties:");
const props = Object.keys(prisma).filter(k => !k.startsWith("_"));
console.log(props);
process.exit(0);
