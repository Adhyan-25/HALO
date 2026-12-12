import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const manifest = "tools/npm-cli/package.json";
const { files } = JSON.parse(readFileSync(join(root, manifest), "utf8"));
const output = join(root, "dist");
const staging = mkdtempSync(join(tmpdir(), "halo-npm-"));

try {
  for (const [source, target] of [
    [manifest, "package.json"],
    ["tools/npm-cli/README.md", "README.md"],
    ...files.map(file => [file, file])
  ]) {
    const destination = join(staging, target);
    mkdirSync(dirname(destination), { recursive: true });
    copyFileSync(join(root, source), destination);
  }
  mkdirSync(output, { recursive: true });
  execFileSync(process.execPath, [process.env.npm_execpath, "pack", "--pack-destination", output], {
    cwd: staging,
    stdio: "inherit"
  });
} finally {
  rmSync(staging, { recursive: true, force: true });
}
