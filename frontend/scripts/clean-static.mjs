// Remove only the legacy React dashboard's build output. The /insights app lives in the same
// static folder and must survive a rebuild.
import { rm } from "node:fs/promises";

const root = new URL("../../src/yoraito_reporting/web/static/", import.meta.url);
await rm(new URL("assets/", root), { recursive: true, force: true });
await rm(new URL("index.html", root), { force: true });
