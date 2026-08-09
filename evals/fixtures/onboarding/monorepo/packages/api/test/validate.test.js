import assert from "node:assert/strict";
import test from "node:test";
import { valid } from "../src/validate.js";

test("rejects empty values", () => assert.equal(valid(""), false));
