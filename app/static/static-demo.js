(() => {
  const WL_KEY = "trendlens_static_watchlist_v1";
  const NOTES_KEY = "trendlens_static_notes_v1";
  const CUSTOM_REPOS_KEY = "trendlens_static_custom_repos_v1";

  let seedRepos = [];
  let customRepos = [];
  const jobs = new Map();

  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function writeJson(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Ignore storage quota errors in restricted browsing contexts
    }
  }

  function allRepos() {
    const merged = [...seedRepos];
    for (const c of customRepos) {
      const idx = merged.findIndex((r) => r.full_name.toLowerCase() === c.full_name.toLowerCase());
      if (idx >= 0) merged[idx] = { ...merged[idx], ...c };
      else merged.push(c);
    }
    return merged.sort((a, b) => (b.today_stars || 0) - (a.today_stars || 0) || (b.stars || 0) - (a.stars || 0));
  }

  function classify(fullName, desc, lang) {
    const hay = `${fullName} ${desc || ""} ${lang || ""}`.toLowerCase();
    const rules = [
      ["Agent / Workflow", ["agent", "mcp", "workflow", "orchestr", "autogen", "crew", "langgraph", "browser-use", "claude", "codex"]],
      ["Inference / Local AI", ["inference", "llama", "vllm", "gguf", "ollama", "quantiz", "cuda", "tensor", "runtime", "engine"]],
      ["AI Frontend / UI", ["webui", "frontend", "react", "next.js", "svelte", "canvas", "dashboard", "chat ui", "copilot"]],
      ["DevTools / CLI", ["cli", "terminal", "obsidian", "devtools", "sdk", "linter", "package manager", "memory", "vault"]],
    ];
    for (const [cat, kws] of rules) {
      if (kws.some((k) => hay.includes(k))) return cat;
    }
    return "AI / Tooling";
  }

  function analyzeInBrowser(ctx) {
    const fullName = ctx.full_name || "";
    const desc = (ctx.description || "").trim();
    const readme = (ctx.readme_excerpt || "").trim();
    const lang = (ctx.language || "").trim();
    const cat = ctx.category || classify(fullName, desc, lang);

    const headings = [];
    const bullets = [];
    for (const line of readme.split(/\r?\n/)) {
      const s = line.trim();
      const hm = s.match(/^#{1,3}\s+(.+)$/);
      if (hm) headings.push(hm[1].trim());
      else if ((s.startsWith("- ") || s.startsWith("* ")) && s.length > 6) bullets.push(s.slice(2).trim());
    }

    const what = desc || bullets[0] || `${fullName} 是一个 ${lang || "多语言"} 开源项目。`;
    const parts = [];
    if (ctx.tree && ctx.tree.length) parts.push(`顶层结构包含：${ctx.tree.slice(0, 6).join(", ")}`);
    if (headings.length) parts.push(`README 核心章节覆盖：${headings.slice(0, 5).join(" / ")}`);
    if (bullets.length) parts.push(`关键模块信号：${bullets.slice(0, 2).join("；")}`);
    const architecture = parts.length
      ? `${parts.join("。")}。`
      : `归类为 ${cat} 方向，主要基于 ${lang || "脚本"} 构建。`;

    const tradeoffs = `同类 ${cat} 仓库通常在「通用扩展性 vs 启动速度/依赖体量」间做取舍；精读时可重点对比其依赖深度、插件边界与错误处理路径。`;
    const entryPoints = [
      `本地 clone 后先跑通 README 最小示例与测试，确认 ${lang || "主"} 环境依赖边界`,
      `围绕 ${cat} 场景寻找尚未覆盖的边缘格式、限流降级或可观测性指标作为二开切口`,
    ];

    const stack = lang ? [lang] : [];
    const low = `${(ctx.tree || []).join(" ")} ${readme}`.toLowerCase();
    for (const [label, needles] of [
      ["FastAPI", ["fastapi"]],
      ["Playwright", ["playwright"]],
      ["Docker", ["dockerfile", "docker-compose"]],
      ["React / TS", ["package.json", "tsconfig", "react", "svelte"]],
      ["Rust", ["cargo.toml"]],
      ["SQLite", ["sqlite"]],
    ]) {
      if (needles.some((n) => low.includes(n)) && !stack.includes(label)) stack.push(label);
    }

    return {
      what_it_does: what,
      architecture,
      tradeoffs,
      entry_points: entryPoints,
      tech_stack: stack.slice(0, 6),
      category: cat,
      mode: "rule-based",
      model: "browser-static-preview",
    };
  }

  async function init() {
    try {
      const resp = await fetch("./demo-data.json");
      if (resp.ok) {
        const data = await resp.json();
        seedRepos = Array.isArray(data.items) ? data.items : [];
      }
    } catch {
      seedRepos = [];
    }
    customRepos = readJson(CUSTOM_REPOS_KEY, []);
  }

  function getWatchlist() {
    const wl = readJson(WL_KEY, []);
    const notes = readJson(NOTES_KEY, []);
    return wl.map((item) => ({
      ...item,
      notes_count: notes.filter((n) => n.watchlist_id === item.id).length,
    }));
  }

  async function request(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const url = new URL(path, "http://static.local");
    const pathname = url.pathname;
    const body = options.body ? JSON.parse(options.body) : {};

    if (pathname === "/api/health") {
      return {
        status: "ok",
        version: "0.1.0-static",
        demo_mode: true,
        llm_configured: false,
        repos: allRepos().length,
      };
    }

    if (pathname === "/api/auth/me") {
      return { user: { id: 1, username: "demo-visitor" } };
    }

    if (pathname === "/api/trending/sync") {
      return { synced: allRepos().length, source: "demo", total: allRepos().length };
    }

    if (pathname === "/api/trending") {
      const repos = allRepos();
      const cats = {};
      for (const r of repos) cats[r.category] = (cats[r.category] || 0) + 1;

      const catFilter = (url.searchParams.get("category") || "").trim();
      const langFilter = (url.searchParams.get("language") || "").trim().toLowerCase();
      const qFilter = (url.searchParams.get("q") || "").trim().toLowerCase();

      const filtered = repos.filter((r) => {
        if (catFilter && r.category !== catFilter) return false;
        if (langFilter && (r.language || "").toLowerCase() !== langFilter) return false;
        if (qFilter) {
          const hay = `${r.full_name} ${r.description || ""}`.toLowerCase();
          if (!hay.includes(qFilter)) return false;
        }
        return true;
      });
      return { total: filtered.length, items: filtered, categories: cats, source: "demo", demo_mode: true };
    }

    if (pathname === "/api/repos/analyze" && method === "POST") {
      const raw = String(body.full_name || "").trim()
        .replace(/^https?:\/\/github\.com\//i, "")
        .replace(/\/+$/, "")
        .replace(/\.git$/i, "");
      const parts = raw.split("/").filter(Boolean);
      if (parts.length < 2) throw new Error("请输入有效的 owner/repo 格式");
      const fullName = `${parts[0]}/${parts[1]}`;
      const jobId = `static_${Date.now()}`;
      jobs.set(jobId, { id: jobId, repo_full_name: fullName, status: "queued", progress: 5, step_message: "已进入静态演示队列" });
      return { job: jobs.get(jobId) };
    }

    const repoMatch = pathname.match(/^\/api\/repos\/([^/]+)\/([^/]+)$/);
    if (repoMatch && method === "GET") {
      const fullName = decodeURIComponent(repoMatch[1]) + "/" + decodeURIComponent(repoMatch[2]);
      const found = allRepos().find((r) => r.full_name.toLowerCase() === fullName.toLowerCase());
      if (!found) throw new Error("未找到该仓库");
      return found;
    }

    if (pathname === "/api/watchlist" && method === "GET") {
      return { items: getWatchlist() };
    }

    if (pathname === "/api/watchlist" && method === "POST") {
      const target = allRepos().find((r) => r.full_name.toLowerCase() === String(body.repo_full_name || "").toLowerCase());
      if (!target) throw new Error("仓库尚未入库，请先执行拆解");
      const wl = readJson(WL_KEY, []);
      const existing = wl.find((w) => w.full_name.toLowerCase() === target.full_name.toLowerCase());
      if (existing) return { item: existing };
      const item = {
        id: Date.now(),
        user_id: 1,
        study_status: body.study_status || "todo",
        full_name: target.full_name,
        description: target.description || "",
        language: target.language || "",
        stars: target.stars || 0,
        category: target.category || "Open Source",
        url: target.url || `https://github.com/${target.full_name}`,
      };
      wl.unshift(item);
      writeJson(WL_KEY, wl);
      return { item };
    }

    const wlPatch = pathname.match(/^\/api\/watchlist\/(\d+)$/);
    if (wlPatch && method === "PATCH") {
      const id = Number(wlPatch[1]);
      const wl = readJson(WL_KEY, []);
      const idx = wl.findIndex((w) => w.id === id);
      if (idx < 0) throw new Error("收藏记录不存在");
      wl[idx].study_status = body.study_status || wl[idx].study_status;
      writeJson(WL_KEY, wl);
      return { item: wl[idx] };
    }

    if (wlPatch && method === "DELETE") {
      const id = Number(wlPatch[1]);
      const wl = readJson(WL_KEY, []).filter((w) => w.id !== id);
      const notes = readJson(NOTES_KEY, []).filter((n) => n.watchlist_id !== id);
      writeJson(WL_KEY, wl);
      writeJson(NOTES_KEY, notes);
      return { deleted: true, id };
    }

    const notesPath = pathname.match(/^\/api\/watchlist\/(\d+)\/notes$/);
    if (notesPath && method === "GET") {
      const wlId = Number(notesPath[1]);
      const notes = readJson(NOTES_KEY, []).filter((n) => n.watchlist_id === wlId);
      return { items: notes };
    }

    if (notesPath && method === "POST") {
      const wlId = Number(notesPath[1]);
      const notes = readJson(NOTES_KEY, []);
      const note = {
        id: Date.now(),
        watchlist_id: wlId,
        title: (body.title || "").trim() || "架构学习笔记",
        content_md: (body.content_md || "").trim(),
      };
      notes.unshift(note);
      writeJson(NOTES_KEY, notes);
      return { note };
    }

    const noteMut = pathname.match(/^\/api\/notes\/(\d+)$/);
    if (noteMut && method === "PATCH") {
      const id = Number(noteMut[1]);
      const notes = readJson(NOTES_KEY, []);
      const idx = notes.findIndex((n) => n.id === id);
      if (idx < 0) throw new Error("学习笔记不存在");
      notes[idx].title = (body.title || "").trim() || notes[idx].title;
      notes[idx].content_md = (body.content_md || "").trim() || notes[idx].content_md;
      writeJson(NOTES_KEY, notes);
      return { note: notes[idx] };
    }

    if (noteMut && method === "DELETE") {
      const id = Number(noteMut[1]);
      const notes = readJson(NOTES_KEY, []).filter((n) => n.id !== id);
      writeJson(NOTES_KEY, notes);
      return { deleted: true, id };
    }

    throw new Error(`静态演示模式不支持操作：${pathname}`);
  }

  async function streamJob(jobId, onEvent) {
    const job = jobs.get(jobId);
    if (!job) {
      onEvent({ id: jobId, status: "not_found", progress: 0, step_message: "任务不存在" });
      return;
    }
    const fullName = job.repo_full_name;
    onEvent({ id: jobId, status: "running", progress: 28, step_message: `正在拉取 ${fullName} 上下文...` });

    const existing = allRepos().find((r) => r.full_name.toLowerCase() === fullName.toLowerCase());
    let ctx = existing
      ? { ...existing }
      : {
          full_name: fullName,
          owner: fullName.split("/")[0],
          name: fullName.split("/")[1],
          description: "",
          language: "",
          stars: 0,
          forks: 0,
          today_stars: 0,
          url: `https://github.com/${fullName}`,
          readme_excerpt: "",
          tree: [],
        };

    // Fetch live public metadata from GitHub REST API when available
    try {
      const metaResp = await fetch(`https://api.github.com/repos/${encodeURIComponent(fullName.split("/")[0])}/${encodeURIComponent(fullName.split("/")[1])}`);
      if (metaResp.ok) {
        const meta = await metaResp.json();
        ctx.full_name = meta.full_name || fullName;
        ctx.description = meta.description || ctx.description;
        ctx.language = meta.language || ctx.language;
        ctx.stars = Number(meta.stargazers_count || ctx.stars || 0);
        ctx.forks = Number(meta.forks_count || ctx.forks || 0);
        ctx.url = meta.html_url || ctx.url;
      }
      const readmeResp = await fetch(`https://api.github.com/repos/${encodeURIComponent(fullName.split("/")[0])}/${encodeURIComponent(fullName.split("/")[1])}/readme`);
      if (readmeResp.ok) {
        const rData = await readmeResp.json();
        if (rData.encoding === "base64" && rData.content) {
          const bin = atob(rData.content.replace(/\s+/g, ""));
          const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
          ctx.readme_excerpt = new TextDecoder("utf-8").decode(bytes).slice(0, 3200);
        }
      }
    } catch {
      // Fall back smoothly when browser network is offline or rate-limited
    }

    onEvent({ id: jobId, status: "running", progress: 72, step_message: "正在构建四维架构简报（静态演示模式）..." });
    await new Promise((r) => setTimeout(r, 180));

    const analysis = analyzeInBrowser(ctx);
    ctx.category = analysis.category;
    ctx.analysis = analysis;

    const cIdx = customRepos.findIndex((r) => r.full_name.toLowerCase() === ctx.full_name.toLowerCase());
    if (cIdx >= 0) customRepos[cIdx] = ctx;
    else customRepos.push(ctx);
    writeJson(CUSTOM_REPOS_KEY, customRepos);

    onEvent({
      id: jobId,
      status: "completed",
      progress: 100,
      step_message: "拆解完成 (static-preview)",
      result: analysis,
    });
  }

  window.TRENDLENS_DEMO_BRIDGE = {
    isStatic: true,
    init,
    request,
    streamJob,
    getUser: () => ({ id: 1, username: "demo-visitor" }),
  };
})();
