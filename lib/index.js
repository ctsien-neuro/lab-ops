// dsh-lab-ops host adapter (pure Node ESM, zero runtime dependencies).
// Serves the shared offline dashboard.html and read-only JSON snapshots from
// mcp/lab_ops_mcp.py while optionally registering skills/lab-ops.

import { execFile, execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const name = "lab-ops";
// Keep webServer optional via ctx.inject(['webServer'], ...) so non-web profiles
// (headless / acp / sdk) never block waiting for webServer.
export const inject = [];

const VALID_TABS = new Set(["overview", "people", "projects", "ideas", "equipment", "protocols"]);
const VALID_LANGS = new Set(["auto", "zh", "en"]);
const AS_OF_RE = /^\d{4}-\d{2}$/;
const LOOPBACK_ADDRS = new Set(["127.0.0.1", "::1", "::ffff:127.0.0.1"]);

export function resolvePluginPaths(metaUrl = import.meta.url) {
  const libDir = dirname(fileURLToPath(metaUrl));
  const candidates = [
    resolve(libDir, ".."), // staged dsh-plugin-dist layout
    resolve(libDir, "..", "..", ".."), // repo platforms/dsh/lib layout
  ];
  for (const root of candidates) {
    const mcpScript = join(root, "mcp", "lab_ops_mcp.py");
    const dashboardHtml = join(root, "mcp", "dashboard.html");
    const skillDir = join(root, "skills", "lab-ops");
    if (existsSync(mcpScript) && existsSync(dashboardHtml)) {
      return { root, mcpScript, dashboardHtml, skillDir };
    }
  }
  const fallback = candidates[0];
  return {
    root: fallback,
    mcpScript: join(fallback, "mcp", "lab_ops_mcp.py"),
    dashboardHtml: join(fallback, "mcp", "dashboard.html"),
    skillDir: join(fallback, "skills", "lab-ops"),
  };
}

let cachedPython = null;

export function findPythonCommand() {
  if (cachedPython) return cachedPython;
  const envPy = (process.env.LAB_OPS_PYTHON || "").trim();
  const candidates = [];
  if (envPy) candidates.push({ cmd: envPy, prefix: [] });
  candidates.push({ cmd: "python3", prefix: [] });
  candidates.push({ cmd: "python", prefix: [] });
  candidates.push({ cmd: "py", prefix: ["-3"] });

  for (const item of candidates) {
    try {
      execFileSync(item.cmd, [...item.prefix, "--version"], {
        stdio: "ignore",
        timeout: 4000,
        windowsHide: true,
      });
      cachedPython = item;
      return item;
    } catch {
      // Try next candidate.
    }
  }
  throw new Error("Python 3.8+ not found (set LAB_OPS_PYTHON to override).");
}

function buildSafeSnapshotArgs(options = {}) {
  const args = ["--snapshot-json"];
  const tab = String(options.tab || "overview");
  args.push("--tab", VALID_TABS.has(tab) ? tab : "overview");

  const lang = String(options.lang || "");
  if (VALID_LANGS.has(lang)) {
    args.push("--lang", lang);
  }
  const asOf = String(options.as_of || "").trim();
  if (AS_OF_RE.test(asOf)) {
    args.push("--as-of", asOf);
  }
  const cfgPath = String(options.config_path || "").trim();
  if (cfgPath) {
    args.push("--config", cfgPath);
  }
  return args;
}

export function readSnapshot(options = {}, paths = resolvePluginPaths()) {
  const py = findPythonCommand();
  const args = [...py.prefix, paths.mcpScript, ...buildSafeSnapshotArgs(options)];
  return new Promise((resolvePromise, rejectPromise) => {
    execFile(
      py.cmd,
      args,
      {
        encoding: "utf8",
        timeout: 15000,
        maxBuffer: 10 * 1024 * 1024,
        windowsHide: true,
      },
      (err, stdout, stderr) => {
        if (err) {
          const detail = (stderr || err.message || "").trim().slice(0, 400);
          rejectPromise(new Error(`lab_ops_mcp snapshot failed: ${detail}`));
          return;
        }
        try {
          resolvePromise(JSON.parse(stdout));
        } catch (parseErr) {
          rejectPromise(new Error(`Invalid snapshot JSON: ${parseErr.message}`));
        }
      },
    );
  });
}

export function isTrustedRequest(ctx, req) {
  const conn = ctx && typeof ctx.get === "function" ? ctx.get("connection") : ctx?.connection;
  if (conn && typeof conn.requestRejection === "function") {
    return conn.requestRejection(req) === undefined;
  }
  if (conn && typeof conn.isTrustedRequest === "function") {
    return Boolean(conn.isTrustedRequest(req));
  }
  const remote = req?.socket?.remoteAddress || req?.connection?.remoteAddress || "";
  return LOOPBACK_ADDRS.has(remote);
}

function writeResponse(res, status, contentType, body) {
  const buf = Buffer.isBuffer(body) ? body : Buffer.from(String(body), "utf8");
  res.writeHead(status, {
    "Content-Type": contentType,
    "Content-Length": String(buf.length),
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
  });
  res.end(buf);
}

function writeJson(res, status, payload) {
  writeResponse(res, status, "application/json; charset=utf-8", JSON.stringify(payload));
}

export function createLabOpsRoutes(ctx, opts = {}) {
  const paths = opts.paths || resolvePluginPaths();
  return [
    {
      kind: "exact",
      path: "/api/lab-ops/dashboard.html",
      handler: async (req, res) => {
        if (!isTrustedRequest(ctx, req)) {
          writeJson(res, 403, { error: "forbidden" });
          return;
        }
        if (req.method !== "GET") {
          writeJson(res, 405, { error: "method_not_allowed", read_only: true });
          return;
        }
        try {
          const html = await readFile(paths.dashboardHtml, "utf8");
          writeResponse(res, 200, "text/html; charset=utf-8", html);
        } catch (err) {
          writeJson(res, 500, { error: "dashboard_read_failed", message: String(err?.message || err) });
        }
      },
    },
    {
      kind: "exact",
      path: "/api/lab-ops/snapshot",
      handler: async (req, res) => {
        if (!isTrustedRequest(ctx, req)) {
          writeJson(res, 403, { error: "forbidden" });
          return;
        }
        if (req.method !== "GET") {
          writeJson(res, 405, { error: "method_not_allowed", read_only: true });
          return;
        }
        const url = new URL(req.url || "/api/lab-ops/snapshot", "http://127.0.0.1");
        const options = {
          config_path: url.searchParams.get("config_path") || "",
          as_of: url.searchParams.get("as_of") || "",
          tab: url.searchParams.get("tab") || "overview",
          lang: url.searchParams.get("lang") || "",
        };
        try {
          const snapshot = await readSnapshot(options, paths);
          writeJson(res, 200, snapshot);
        } catch (err) {
          writeJson(res, 500, { error: "snapshot_failed", message: String(err?.message || err) });
        }
      },
    },
  ];
}

function registerBundledSkill(ctx, skillDir) {
  if (!existsSync(join(skillDir, "SKILL.md"))) return;
  if (typeof ctx.inject !== "function") return;
  try {
    ctx.inject(["skills"], (sctx) => {
      const skills = sctx?.skills || (typeof sctx?.get === "function" ? sctx.get("skills") : undefined);
      if (!skills) return;
      try {
        if (typeof skills.addRoot === "function") {
          const dispose = skills.addRoot(dirname(skillDir));
          if (typeof dispose === "function" && typeof sctx.on === "function") {
            sctx.on("dispose", dispose);
          }
        }
      } catch {
        // Optional skill root auto-registration; standalone SKILL.md install remains supported.
      }
    });
  } catch {
    // Never block plugin load if host skills service uses a different signature.
  }
}

export function apply(ctx) {
  if (!ctx || typeof ctx !== "object") return;
  const paths = resolvePluginPaths();
  registerBundledSkill(ctx, paths.skillDir);

  if (typeof ctx.inject !== "function") return;
  ctx.inject(["webServer"], (sctx) => {
    const webServer = sctx?.webServer || (typeof sctx?.get === "function" ? sctx.get("webServer") : undefined);
    if (!webServer || typeof webServer.register !== "function") return;
    const mount = () => {
      const disposers = createLabOpsRoutes(ctx, { paths }).map((route) => webServer.register(route));
      return () => {
        for (const dispose of disposers) {
          if (typeof dispose === "function") dispose();
        }
      };
    };
    if (typeof sctx.effect === "function") {
      sctx.effect(mount, "dsh-lab-ops: routes");
    } else {
      const dispose = mount();
      if (typeof sctx.on === "function") sctx.on("dispose", dispose);
    }
  });
}
