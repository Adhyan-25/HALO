// A portable command set for HALO. Text arrives on stdin, never on the command line.
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { spawnSync } = require("node:child_process");

const commands = ["node --version", "node --check", "wc -l", "wc -w", "wc -c",
  "head", "tail", "sort", "uniq", "sha256sum", "date -u"];
const noInput = command => command === "node --version" || command === "date -u";

function validate(args, document) {
  if (!args || !Object.hasOwn(args, "command") || !commands.includes(args.command) ||
      Object.keys(args).some(key => !["command", "input"].includes(key)) ||
      (Object.hasOwn(args, "input") && (typeof args.input !== "string" || Buffer.byteLength(args.input) > 12000)) ||
      (!noInput(args.command) && args.input === undefined && document === undefined)) {
    throw new Error("Choose a supported CLI command and supply text or an attachment.");
  }
}

function execute(args, document, signal) {
  validate(args, document);
  signal?.throwIfAborted();
  const {command} = args;
  const input = noInput(command) ? "" : args.input ?? document;
  const argv = command.startsWith("node ") ? [command.slice(5)] : [__filename, command];
  const result = spawnSync(process.execPath, argv, {
    input, encoding:"utf8", shell:false, windowsHide:true, timeout:4000, maxBuffer:65536,
    env: process.env.SystemRoot ? {SystemRoot:process.env.SystemRoot} : {},
  });
  if (result.error || (result.status !== 0 && !(command === "node --check" && result.status === 1)))
    throw new Error("Local command did not finish.");
  const output = result.status ? result.stderr.split("\n    at ")[0] : result.stdout || (command === "node --check" ? "Syntax OK" : "");
  return JSON.stringify({exit:result.status, output:output.slice(0, 1600), truncated:output.length > 1600});
}

module.exports = { commands, validate, execute, noInput };

if (require.main === module) {
  const input = readFileSync(0, "utf8");
  const lines = input.replace(/\r\n/g, "\n").split("\n");
  if (lines.at(-1) === "") lines.pop();
  switch (process.argv[2]) {
    case "wc -l": console.log(input.split("\n").length - 1); break;
    case "wc -w": console.log(input.match(/\S+/gu)?.length ?? 0); break;
    case "wc -c": console.log(Buffer.byteLength(input)); break;
    case "head": console.log(lines.slice(0, 10).join("\n")); break;
    case "tail": console.log(lines.slice(-10).join("\n")); break;
    case "sort": console.log(lines.sort().join("\n")); break;
    case "uniq": console.log(lines.filter((line, i) => !i || line !== lines[i-1]).join("\n")); break;
    case "sha256sum": console.log(createHash("sha256").update(input).digest("hex")); break;
    case "date -u": console.log(new Date().toISOString()); break;
    default: process.exitCode = 2;
  }
}
