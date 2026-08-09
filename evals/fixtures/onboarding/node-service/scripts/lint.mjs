import { readFile } from "node:fs/promises";

const source = await readFile(new URL("../src/add.js", import.meta.url), "utf8");
if (!source.includes("export function add")) {
  throw new Error("expected exported add function");
}
