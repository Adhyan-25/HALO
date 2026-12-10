// Stage only the pinned, official Mozilla browser assets. No code is loaded here.
import { createHash } from "node:crypto";
import { readFile, mkdir, writeFile, rm } from "node:fs/promises";

const source = new URL("../node_modules/pdfjs-dist/", import.meta.url);
const target = new URL("../web/vendor/halo-pdf/", import.meta.url);
const metadata = JSON.parse(await readFile(new URL("package.json", source), "utf8"));
const version = "6.5.438";
if (metadata.name !== "pdfjs-dist" || metadata.version !== version) throw new Error("Unexpected PDF.js version.");
const files = {
  "legacy/build/pdf.min.mjs": "522ad2c83bc8a0010e7f0cc60d0892b77c8d2bf2c9702dc12288311d94270f42",
  "legacy/build/pdf.worker.min.mjs": "b4c8353ded0d88d2e2009574a29eb4e0c3ff7e942ecdf51ef5f71566a9667f31",
  LICENSE: "0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594",
};
await mkdir(target, { recursive: true });
await rm(new URL("ready.json", target), { force: true });
for (const [path, expected] of Object.entries(files)) {
  const bytes = await readFile(new URL(path, source));
  if (createHash("sha256").update(bytes).digest("hex") !== expected) throw new Error("Unexpected PDF.js asset checksum.");
  await writeFile(new URL(path.split("/").at(-1), target), bytes);
}
await writeFile(new URL("ready.json", target), JSON.stringify({ version }));
