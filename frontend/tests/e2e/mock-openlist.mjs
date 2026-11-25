import { createServer } from "node:http";

function createTree() {
  return new Set(["/", "/anime"]);
}

function json(response, status, body) {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(body));
}

function readJson(request) {
  return new Promise((resolve) => {
    let data = "";
    request.on("data", (chunk) => {
      data += chunk;
    });
    request.on("end", () => {
      try {
        resolve(JSON.parse(data));
      } catch {
        resolve({});
      }
    });
  });
}

function pathName(path) {
  const parts = path.split("/").filter(Boolean);
  return parts.at(-1) ?? "/";
}

function start(port, readOnly) {
  const tree = createTree();
  const server = createServer(async (request, response) => {
    const url = new URL(request.url ?? "/", `http://127.0.0.1:${port}`);

    if (request.method === "GET" && url.pathname === "/health") {
      json(response, 200, { ok: true });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/auth/login") {
      await readJson(request);
      json(response, 200, { code: 200, data: { token: "mock-token" } });
      return;
    }

    if (
      readOnly &&
      url.pathname.startsWith("/api/fs/") &&
      !["/api/fs/list", "/api/fs/get"].includes(url.pathname)
    ) {
      if (request.method === "PUT") request.resume();
      else await readJson(request);
      json(response, 403, { code: 403, message: "read-only" });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/list") {
      await readJson(request);
      json(response, 200, { code: 200, data: { content: [], total: 0 } });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/get") {
      const body = await readJson(request);
      const path = String(body.path ?? "");
      if (!tree.has(path)) {
        json(response, 404, { code: 404, message: "not found" });
        return;
      }
      json(response, 200, {
        code: 200,
        data: { name: pathName(path), is_dir: true, size: 0, modified: null },
      });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/mkdir") {
      const body = await readJson(request);
      tree.add(String(body.path));
      json(response, 200, { code: 200, data: {} });
      return;
    }

    if (request.method === "PUT" && url.pathname === "/api/fs/put") {
      request.resume();
      const filePath = decodeURIComponent(String(request.headers["file-path"] ?? ""));
      tree.add(filePath);
      json(response, 200, { code: 200, data: {} });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/rename") {
      const body = await readJson(request);
      const path = String(body.path ?? "");
      const name = String(body.name ?? "");
      const parent = path.slice(0, path.lastIndexOf("/")) || "/";
      const destination = `${parent === "/" ? "" : parent}/${name}`;
      if (tree.has(path)) {
        tree.delete(path);
        tree.add(destination);
      }
      json(response, 200, { code: 200, data: {} });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/move") {
      const body = await readJson(request);
      const sourceDir = String(body.src_dir ?? "");
      const destinationDir = String(body.dst_dir ?? "");
      for (const name of body.names ?? []) {
        const source = `${sourceDir === "/" ? "" : sourceDir}/${name}`;
        const destination = `${destinationDir === "/" ? "" : destinationDir}/${name}`;
        if (tree.has(source)) {
          tree.delete(source);
          tree.add(destination);
        }
      }
      json(response, 200, { code: 200, data: {} });
      return;
    }

    if (request.method === "POST" && url.pathname === "/api/fs/remove") {
      const body = await readJson(request);
      const dir = String(body.dir ?? "");
      for (const name of body.names ?? []) {
        tree.delete(`${dir === "/" ? "" : dir}/${name}`);
      }
      json(response, 200, { code: 200, data: {} });
      return;
    }

    json(response, 404, { code: 404, message: "not found" });
  });

  server.listen(port, "127.0.0.1");
  return server;
}

const writable = start(5244, false);
const readOnly = start(5245, true);

for (const signal of ["SIGTERM", "SIGINT"]) {
  process.on(signal, () => {
    writable.close();
    readOnly.close();
  });
}
