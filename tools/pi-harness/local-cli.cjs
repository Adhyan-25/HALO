// A portable command set for HALO. Text arrives on stdin, never on the command line.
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
  if (!command.startsWith("node ")) {
    // This bounded text work cannot touch files or execute input. Keep it in
    // the agent instead of booting another Node runtime for every operation.
    return resultText(0, builtin(command, input.toWellFormed()) + "\n");
  }

  // Native Node options keep the existing child, environment and resource limits.
  const {spawnSync} = require("node:child_process");
  const result = spawnSync(process.execPath, [command.slice(5)], {
    input, encoding:"utf8", shell:false, windowsHide:true, timeout:4000, maxBuffer:65536,
    env: process.env.SystemRoot ? {SystemRoot:process.env.SystemRoot} : {},
  });
  if (result.error || (result.status !== 0 && !(command === "node --check" && result.status === 1)))
    throw new Error("Local command did not finish.");
  const output = result.status ? result.stderr.split("\n    at ")[0] : result.stdout || (command === "node --check" ? "Syntax OK" : "");
  return resultText(result.status, output);
}

function resultText(exit, output) {
  return JSON.stringify({exit, output:output.slice(0, 1600), truncated:output.length > 1600});
}

function builtin(command, input) {
  switch (command) {
    case "wc -l": return String(input.split("\n").length - 1);
    case "wc -w": return String(input.match(/\S+/gu)?.length ?? 0);
    case "wc -c": return String(Buffer.byteLength(input));
    case "sha256sum": return require("node:crypto").createHash("sha256").update(input).digest("hex");
    case "date -u": return new Date().toISOString();
  }
  const lines = input.replace(/\r\n/g, "\n").split("\n");
  if (lines.at(-1) === "") lines.pop();
  switch (command) {
    case "head": return lines.slice(0, 10).join("\n");
    case "tail": return lines.slice(-10).join("\n");
    case "sort": return lines.sort().join("\n");
    case "uniq": return lines.filter((line, i) => !i || line !== lines[i-1]).join("\n");
    default: throw new Error("Choose a supported CLI command.");
  }
}

module.exports = { commands, validate, execute, noInput };

if (require.main === module) {
  const command = process.argv[2];
  if (commands.includes(command) && !command.startsWith("node "))
    console.log(builtin(command, require("node:fs").readFileSync(0, "utf8")));
  else process.exitCode = 2;
}
