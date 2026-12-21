(() => {
  const TOKEN_KEY = "trendlens_token";
  const THEME_KEY = "trendlens_theme";
  const demoBridge = window.TRENDLENS_DEMO_BRIDGE || null;

  const LANG_COLORS = {
    Python: "#3572A5",
    TypeScript: "#3178c6",
    JavaScript: "#f1e05a",
    "C++": "#f34b7d",
    C: "#6b7280",
    Rust: "#dea584",
    Go: "#00ADD8",
    Java: "#b07219",
    Shell: "#89e051",
  };

  const CAT_COLORS = {
    "Agent / Workflow": "#3b82f6",
    "Inference / Local AI": "#eab308",
    "AI Frontend / UI": "#10b981",
    "DevTools / CLI": "#8b5cf6",
    "AI / Tooling": "#64748b",
  };

  const SUN_SVG = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>`;
  const MOON_SVG = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>`;
  const STAR_SVG = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>`;

  const state = {
    view: "radar",
    token: localStorage.getItem(TOKEN_KEY) || "",
    user: null,
    repos: [],
    categories: {},
    categoryFilter: "",
    watchlist: [],
    watchlistByRepo: new Map(),
    activeRepo: null,
    activeEventSource: null,
    editingNoteId: null,
    authMode: "login",
    pendingBookmarkRepo: null,
  };

  const $ = (id) => document.getElementById(id);

  function esc(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const raw = String(url ?? "").trim();
    if (/^https?:\/\//i.test(raw)) return raw;
    return "https://github.com";
  }

  function formatStars(num) {
    const n = Number(num || 0);
    if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
    return String(n);
  }

  function catColor(cat) {
    return CAT_COLORS[cat] || "#64748b";
  }

  function langColor(lang) {
    return LANG_COLORS[lang] || "#94a3b8";
  }

  function repoTitleHtml(fullName) {
    const idx = String(fullName || "").indexOf("/");
    if (idx === -1) return esc(fullName);
    const owner = fullName.slice(0, idx);
    const name = fullName.slice(idx + 1);
    return `<span class="row-owner">${esc(owner)}/</span>${esc(name)}`;
  }

  function showToast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  function applyTheme(theme) {
    const target = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", target);
    localStorage.setItem(THEME_KEY, target);
    $("theme-toggle").innerHTML = target === "light" ? MOON_SVG : SUN_SVG;
  }

  async function api(path, options = {}) {
    if (demoBridge) {
      return await demoBridge.request(path, options);
    }
    const headers = { ...(options.headers || {}) };
    if (state.token) {
      headers.Authorization = `Bearer ${state.token}`;
    }
    if (options.body && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const resp = await fetch(path, { ...options, headers });
    let data = null;
    try {
      data = await resp.json();
    } catch {
      data = null;
    }
    if (!resp.ok) {
      const detail = (data && data.detail) || `请求失败 (${resp.status})`;
      const err = new Error(detail);
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function setView(viewName) {
    state.view = viewName;
    $("nav-radar").setAttribute("aria-selected", viewName === "radar" ? "true" : "false");
    $("nav-watchlist").setAttribute("aria-selected", viewName === "watchlist" ? "true" : "false");
    $("view-radar").classList.toggle("hidden", viewName !== "radar");
    $("view-watchlist").classList.toggle("hidden", viewName !== "watchlist");
    if (viewName === "watchlist") {
      renderWatchlist();
    }
  }

  function renderAuthSlot() {
    const slot = $("auth-slot");
    if (demoBridge) {
      slot.innerHTML = `<a class="btn btn-secondary btn-sm" href="https://github.com/KrLito7/trendlens" target="_blank" rel="noopener noreferrer">完整源码 GitHub ↗</a>`;
      return;
    }
    if (state.user) {
      slot.innerHTML = `
        <span class="status-chip">@${esc(state.user.username)}</span>
        <button class="text-btn" id="logout-btn" type="button">退出</button>
      `;
      $("logout-btn").addEventListener("click", logout);
    } else {
      slot.innerHTML = `<button class="btn btn-secondary btn-sm" id="open-auth-btn" type="button">登录 / 注册</button>`;
      $("open-auth-btn").addEventListener("click", () => openAuthModal("login"));
    }
  }

  function logout() {
    state.token = "";
    state.user = null;
    state.watchlist = [];
    state.watchlistByRepo = new Map();
    localStorage.removeItem(TOKEN_KEY);
    renderAuthSlot();
    updateWatchlistCount();
    renderTelemetry(state._lastSource || "cache");
    renderRepos();
    if (state.view === "watchlist") renderWatchlist();
    if (state.activeRepo) {
      renderInspectorHeaderAndAnalysis();
      renderInspectorNotes();
    }
    showToast("已退出登录");
  }

  function updateWatchlistCount() {
    $("watchlist-count").textContent = String(state.watchlist.length);
  }

  async function refreshSessionAndWatchlist() {
    if (demoBridge) {
      state.user = demoBridge.getUser();
      const wl = await api("/api/watchlist");
      state.watchlist = wl.items || [];
      state.watchlistByRepo = new Map(
        state.watchlist.map((item) => [item.full_name.toLowerCase(), item])
      );
      renderAuthSlot();
      updateWatchlistCount();
      return;
    }
    if (!state.token) {
      state.user = null;
      state.watchlist = [];
      state.watchlistByRepo = new Map();
      renderAuthSlot();
      updateWatchlistCount();
      return;
    }
    try {
      const me = await api("/api/auth/me");
      state.user = me.user;
      const wl = await api("/api/watchlist");
      state.watchlist = wl.items || [];
      state.watchlistByRepo = new Map(
        state.watchlist.map((item) => [item.full_name.toLowerCase(), item])
      );
    } catch {
      state.token = "";
      state.user = null;
      state.watchlist = [];
      state.watchlistByRepo = new Map();
      localStorage.removeItem(TOKEN_KEY);
    }
    renderAuthSlot();
    updateWatchlistCount();
  }

  async function loadHealth() {
    if (demoBridge) {
      $("mode-text").textContent = "静态交互预览 · 本地存储";
      return;
    }
    try {
      const h = await api("/api/health");
      const modeText = h.demo_mode ? "演示样本" : "实时抓取";
      const llmText = h.llm_configured ? "LLM" : "规则引擎";
      $("mode-text").textContent = `${modeText} · ${llmText}`;
    } catch {
      $("mode-text").textContent = "本地在线";
    }
  }

  function renderTelemetry(source) {
    state._lastSource = source;
    const allTotal = Object.values(state.categories).reduce((a, b) => a + Number(b || 0), 0) || state.repos.length;
    $("tele-repo-total").textContent = `${state.repos.length} / ${allTotal} 个仓库`;
    $("tele-source-badge").textContent = demoBridge
      ? "静态预览 · 完整服务端见 GitHub"
      : source === "demo"
        ? "演示样本池"
        : "GitHub Trending";

    // Category stacked bar (all pool counts)
    const catEntries = Object.entries(state.categories);
    const catBar = $("category-stacked-bar");
    const catLegend = $("category-legend");
    if (catEntries.length && allTotal > 0) {
      catBar.innerHTML = catEntries
        .map(([cat, cnt]) => {
          const pct = ((Number(cnt) / allTotal) * 100).toFixed(2);
          return `<span class="bar-seg" title="${esc(cat)}: ${esc(cnt)}" style="width:${pct}%;background:${esc(catColor(cat))}"></span>`;
        })
        .join("");
      catLegend.innerHTML = catEntries
        .map(([cat, cnt]) => `
          <button class="legend-item" type="button" data-cat="${esc(cat)}">
            <span class="sq-dot" style="background:${esc(catColor(cat))}"></span>
            <span>${esc(cat)} ${esc(cnt)}</span>
          </button>
        `)
        .join("");
      catLegend.querySelectorAll("[data-cat]").forEach((el) => {
        el.addEventListener("click", () => {
          const c = el.getAttribute("data-cat") || "";
          state.categoryFilter = state.categoryFilter === c ? "" : c;
          loadTrending(false);
        });
      });
    } else {
      catBar.innerHTML = "";
      catLegend.innerHTML = `<span class="tele-meta">暂无分类数据</span>`;
    }

    // Language distribution (computed from active visible repos)
    const langCounts = {};
    for (const r of state.repos) {
      const lang = (r.language || "Other").trim();
      langCounts[lang] = (langCounts[lang] || 0) + 1;
    }
    const langSorted = Object.entries(langCounts).sort((a, b) => b[1] - a[1]).slice(0, 5);
    const visTotal = state.repos.length || 1;
    $("tele-lang-top").textContent = langSorted.length ? `主力：${langSorted[0][0]}` : "—";
    $("lang-stacked-bar").innerHTML = langSorted
      .map(([lang, cnt]) => {
        const pct = ((cnt / visTotal) * 100).toFixed(2);
        return `<span class="bar-seg" style="width:${pct}%;background:${esc(langColor(lang))}" title="${esc(lang)}: ${cnt}"></span>`;
      })
      .join("");
    $("lang-legend").innerHTML = langSorted
      .map(([lang, cnt]) => `
        <span class="legend-item">
          <span class="sq-dot" style="background:${esc(langColor(lang))}"></span>
          <span>${esc(lang)} ${cnt}</span>
        </span>
      `)
      .join("");

    // Peak mover & analyzed coverage
    const peak = state.repos.reduce((best, r) => {
      if (!best || Number(r.today_stars || 0) > Number(best.today_stars || 0)) return r;
      return best;
    }, null);
    $("tele-peak-repo").textContent = peak
      ? `+${Number(peak.today_stars || 0)} today · ${peak.full_name}`
      : "当前筛选无结果";
    const analyzedCnt = state.repos.filter((r) => r.analysis && r.analysis.what_it_does).length;
    $("tele-coverage").textContent = `已拆解 ${analyzedCnt} / ${state.repos.length} · 精读库 ${state.watchlist.length}`;
  }

  async function loadTrending(refresh = false) {
    const q = $("search-input").value.trim();
    const language = $("language-select").value;
    const since = $("since-select").value;
    const params = new URLSearchParams();
    if (state.categoryFilter) params.set("category", state.categoryFilter);
    if (language) params.set("language", language);
    if (q) params.set("q", q);
    if (since) params.set("since", since);
    if (refresh) params.set("refresh", "true");

    $("radar-status").textContent = "正在同步榜单...";
    try {
      const data = await api(`/api/trending?${params.toString()}`);
      state.repos = data.items || [];
      state.categories = data.categories || {};
      renderCategoryChips();
      renderTelemetry(data.source);
      renderRepos();

      $("radar-status").textContent = `共 ${state.repos.length} 项 · 今日增速降序`;

      if (!state.activeRepo && state.repos.length) {
        selectRepository(state.repos[0], false, false);
      } else if (state.activeRepo) {
        const updated = state.repos.find(
          (r) => r.full_name.toLowerCase() === state.activeRepo.full_name.toLowerCase()
        );
        if (updated) {
          state.activeRepo = updated;
          renderInspectorHeaderAndAnalysis();
        }
      }
    } catch (err) {
      $("radar-status").textContent = `加载失败：${err.message}`;
    }
  }

  function renderCategoryChips() {
    const container = $("category-chips");
    const totalAll = Object.values(state.categories).reduce((acc, v) => acc + Number(v || 0), 0);
    const ordered = [
      "Agent / Workflow",
      "Inference / Local AI",
      "AI Frontend / UI",
      "DevTools / CLI",
    ];
    const extras = Object.keys(state.categories).filter((k) => !ordered.includes(k));
    const list = [...ordered.filter((k) => k in state.categories), ...extras];

    const chips = [
      `<button class="cat-chip ${state.categoryFilter === "" ? "active" : ""}" data-category="" type="button">全部 (${totalAll || state.repos.length})</button>`,
      ...list.map((cat) => {
        const active = state.categoryFilter === cat ? "active" : "";
        return `
          <button class="cat-chip ${active}" data-category="${esc(cat)}" type="button">
            <span class="sq-dot" style="background:${esc(catColor(cat))}"></span>
            <span>${esc(cat)}</span>
          </button>
        `;
      }),
    ];
    container.innerHTML = chips.join("");
    container.querySelectorAll(".cat-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.categoryFilter = btn.getAttribute("data-category") || "";
        loadTrending(false);
      });
    });
  }

  function renderRepos() {
    const grid = $("repo-grid");
    if (!state.repos.length) {
      grid.innerHTML = `
        <div class="empty-detail">
          <p>当前筛选条件下暂无仓库。</p>
          <button class="btn btn-secondary btn-sm" id="reset-filters-btn" type="button">重置筛选</button>
        </div>
      `;
      $("reset-filters-btn").addEventListener("click", () => {
        state.categoryFilter = "";
        $("search-input").value = "";
        $("language-select").value = "";
        loadTrending(false);
      });
      return;
    }

    const maxToday = Math.max(
      1,
      ...state.repos.map((r) => Number(r.today_stars || 0))
    );

    grid.innerHTML = state.repos
      .map((repo) => {
        const selected =
          state.activeRepo &&
          state.activeRepo.full_name.toLowerCase() === repo.full_name.toLowerCase();
        const hasAnalysis = Boolean(repo.analysis && repo.analysis.what_it_does);
        const bookmarked = state.watchlistByRepo.has(repo.full_name.toLowerCase());
        const today = Number(repo.today_stars || 0);
        const pct = today > 0 ? Math.max(8, Math.round((today / maxToday) * 100)) : 0;

        return `
          <button
            class="repo-row"
            type="button"
            role="option"
            aria-selected="${selected ? "true" : "false"}"
            data-repo="${esc(repo.full_name)}"
          >
            <div class="row-top">
              <span class="row-name">${repoTitleHtml(repo.full_name)}</span>
              <span class="row-badges">
                ${hasAnalysis ? '<span class="state-pill"><span class="state-dot"></span>已拆解</span>' : ""}
                ${bookmarked ? '<span class="state-pill">已收藏</span>' : ""}
              </span>
            </div>
            <p class="row-desc">${esc(repo.description || "暂无项目简介")}</p>
            <div class="row-foot">
              <span class="row-metrics">
                <span class="lang-item"><span class="lang-dot" style="background:${esc(langColor(repo.language))}"></span>${esc(repo.language || "Multi")}</span>
                <span class="lang-item">${STAR_SVG} ${esc(formatStars(repo.stars))}</span>
                <span>${esc(repo.category || "Open Source")}</span>
              </span>
              ${today > 0 ? `
                <span class="momentum-wrap" title="今日新增 ${today} Stars">
                  <span class="momentum-val">+${esc(today)}</span>
                  <span class="momentum-track"><span class="momentum-fill" style="width:${pct}%"></span></span>
                </span>
              ` : ""}
            </div>
          </button>
        `;
      })
      .join("");

    grid.querySelectorAll(".repo-row").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fullName = btn.getAttribute("data-repo");
        const repoObj = state.repos.find((r) => r.full_name === fullName);
        if (repoObj) selectRepository(repoObj, false, true);
      });
    });
  }

  async function selectRepository(repoObj, autoRun = false, openMobilePane = false) {
    closeSseStream();
    state.editingNoteId = null;
    state.activeRepo = repoObj;

    $("inspector-empty").classList.add("hidden");
    $("inspector-active").classList.remove("hidden");
    $("sse-box").classList.add("hidden");

    if (openMobilePane) {
      $("radar-directory").classList.add("mobile-detail-open");
    }

    renderRepos();
    renderInspectorHeaderAndAnalysis();
    renderInspectorNotes();

    try {
      const [owner, name] = repoObj.full_name.split("/");
      const fresh = await api(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`);
      state.activeRepo = fresh;
      renderInspectorHeaderAndAnalysis();
    } catch {
      // Custom repository will be persisted on job execution
    }

    if (autoRun) {
      await triggerAnalysisJob(repoObj.full_name);
    }
  }

  async function handleBookmark(fullName) {
    if (!state.user) {
      state.pendingBookmarkRepo = fullName;
      openAuthModal("login");
      showToast("请先登录后再收藏仓库");
      return;
    }
    const existing = state.watchlistByRepo.get(fullName.toLowerCase());
    if (existing) {
      showToast(`${fullName} 已在精读库中`);
      setView("watchlist");
      return;
    }
    try {
      await api("/api/watchlist", {
        method: "POST",
        body: JSON.stringify({ repo_full_name: fullName, study_status: "todo" }),
      });
      await refreshSessionAndWatchlist();
      renderTelemetry(state._lastSource || "cache");
      renderRepos();
      if (state.view === "watchlist") renderWatchlist();
      if (state.activeRepo && state.activeRepo.full_name.toLowerCase() === fullName.toLowerCase()) {
        renderInspectorHeaderAndAnalysis();
        renderInspectorNotes();
      }
      showToast(`已收藏 ${fullName}`);
    } catch (err) {
      showToast(err.message);
    }
  }

  function closeSseStream() {
    if (state.activeEventSource) {
      state.activeEventSource.close();
      state.activeEventSource = null;
    }
  }

  function renderReadmePreview(repo) {
    const body = $("readme-preview-body");
    const raw = (repo.readme_excerpt || "").trim();
    if (!raw) {
      body.innerHTML = `<div class="readme-box">当前条目暂未缓存 README 摘要，点击上方「生成架构拆解」将自动拉取仓库目录树与 README。</div>`;
      return;
    }

    const lines = raw.split(/\r?\n/);
    const blocks = [];
    let bullets = [];
    const flushBullets = () => {
      if (bullets.length) {
        blocks.push(`<ul class="readme-bullets">${bullets.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>`);
        bullets = [];
      }
    };

    for (const line of lines.slice(0, 14)) {
      const s = line.trim();
      if (!s) continue;
      const heading = s.match(/^#{1,3}\s+(.+)$/);
      if (heading) {
        flushBullets();
        blocks.push(`<div class="readme-heading">${esc(heading[1])}</div>`);
      } else if (s.startsWith("- ") || s.startsWith("* ")) {
        bullets.push(s.slice(2));
      } else {
        flushBullets();
        blocks.push(`<div>${esc(s)}</div>`);
      }
    }
    flushBullets();

    body.innerHTML = `<div class="readme-box">${blocks.join("")}</div>`;
  }

  function renderInspectorHeaderAndAnalysis() {
    const repo = state.activeRepo;
    if (!repo) return;
    const cat = repo.category || "开源仓库";
    $("drawer-category").innerHTML = `<span class="sq-dot" style="background:${esc(catColor(cat))}"></span><span>${esc(cat)}</span>`;

    const statsParts = [];
    if (repo.language) statsParts.push(repo.language);
    if (repo.stars !== undefined) statsParts.push(`★ ${formatStars(repo.stars)}`);
    if (repo.forks !== undefined) statsParts.push(`Forks ${formatStars(repo.forks)}`);
    $("drawer-stats").textContent = statsParts.join(" · ");
    $("drawer-title").textContent = repo.full_name;
    $("drawer-desc").textContent =
      repo.description || "点击「生成架构拆解」拉取仓库上下文并产出四维报告。";
    $("drawer-github-link").href = safeUrl(repo.url || `https://github.com/${repo.full_name}`);

    const bookmarked = state.watchlistByRepo.has(repo.full_name.toLowerCase());
    $("drawer-bookmark-btn").textContent = bookmarked ? "已在精读库" : "+ 加入精读库";

    renderReadmePreview(repo);

    const analysis = repo.analysis;
    const modeTag = $("analysis-mode-tag");
    const box = $("analysis-content");
    $("drawer-reanalyze-btn").textContent = analysis && analysis.what_it_does ? "重新 SSE 拆解" : "生成架构拆解";

    if (!analysis || !analysis.what_it_does) {
      modeTag.textContent = "待拆解";
      box.innerHTML = `<p class="dim-text">当前尚未生成四维报告，点击上方「生成架构拆解」触发实时流式拆解。</p>`;
      return;
    }

    modeTag.textContent = analysis.mode === "llm" ? `大模型 · ${analysis.model || "LLM"}` : "规则结构引擎";
    const entries = Array.isArray(analysis.entry_points) ? analysis.entry_points : [];
    const stack = Array.isArray(analysis.tech_stack) ? analysis.tech_stack : [];
    box.innerHTML = `
      <div class="analysis-grid">
        <div class="dim-box">
          <h4>核心定位</h4>
          <p class="dim-text">${esc(analysis.what_it_does)}</p>
        </div>
        <div class="dim-box">
          <h4>技术选型取舍</h4>
          <p class="dim-text">${esc(analysis.tradeoffs)}</p>
        </div>
        <div class="dim-box dim-full">
          <h4>系统架构与模块边界</h4>
          <p class="dim-text">${esc(analysis.architecture)}</p>
        </div>
        <div class="dim-box dim-full">
          <h4>二开与贡献 PR 切入点</h4>
          <ul class="dim-list">
            ${entries.map((item) => `<li>${esc(item)}</li>`).join("")}
          </ul>
          ${stack.length ? `<div class="stack-tags">${stack.map((t) => `<span class="stack-tag">${esc(t)}</span>`).join("")}</div>` : ""}
        </div>
      </div>
    `;
  }

  async function triggerAnalysisJob(fullName) {
    closeSseStream();
    $("sse-box").classList.remove("hidden");
    $("sse-status-text").textContent = "正在提交任务...";
    $("sse-percent").textContent = "5%";
    $("sse-progress-bar").style.width = "5%";
    $("sse-step-msg").textContent = "已进入后台队列";
    $("drawer-reanalyze-btn").disabled = true;

    try {
      const res = await api("/api/repos/analyze", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName }),
      });
      const job = res.job;
      subscribeToJobEvents(job.id, fullName);
    } catch (err) {
      $("sse-status-text").textContent = "触发失败";
      $("sse-step-msg").textContent = err.message;
      $("drawer-reanalyze-btn").disabled = false;
    }
  }

  function applyJobProgress(evt, fullName) {
    const pct = Math.max(0, Math.min(100, Number(evt.progress || 0)));
    $("sse-percent").textContent = `${pct}%`;
    $("sse-progress-bar").style.width = `${pct}%`;
    $("sse-step-msg").textContent = evt.step_message || evt.error_message || "";

    const map = {
      queued: "排队中",
      running: "SSE 实时拆解中",
      completed: "拆解完成",
      failed: "拆解失败",
      not_found: "任务未找到",
    };
    $("sse-status-text").textContent = map[evt.status] || evt.status;

    if (evt.status === "completed") {
      closeSseStream();
      $("drawer-reanalyze-btn").disabled = false;
      if (state.activeRepo && state.activeRepo.full_name.toLowerCase() === fullName.toLowerCase()) {
        const [owner, name] = fullName.split("/");
        api(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(name)}`)
          .then((fresh) => {
            state.activeRepo = fresh;
            renderInspectorHeaderAndAnalysis();
          })
          .catch(() => {
            if (evt.result) {
              state.activeRepo.analysis = evt.result;
              renderInspectorHeaderAndAnalysis();
            }
          });
      }
      loadTrending(false);
    } else if (evt.status === "failed" || evt.status === "not_found") {
      closeSseStream();
      $("drawer-reanalyze-btn").disabled = false;
    }
  }

  function subscribeToJobEvents(jobId, fullName) {
    if (demoBridge) {
      demoBridge.streamJob(jobId, (evt) => applyJobProgress(evt, fullName));
      return;
    }
    if (typeof EventSource === "undefined") {
      pollJobFallback(jobId, fullName);
      return;
    }
    const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/events`);
    state.activeEventSource = es;

    es.addEventListener("progress", (e) => {
      try {
        const payload = JSON.parse(e.data);
        applyJobProgress(payload, fullName);
      } catch {
        // Ignore malformed event chunk
      }
    });

    es.onerror = () => {
      closeSseStream();
      pollJobFallback(jobId, fullName);
    };
  }

  async function pollJobFallback(jobId, fullName) {
    for (let i = 0; i < 30; i++) {
      try {
        const job = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
        applyJobProgress(job, fullName);
        if (job.status === "completed" || job.status === "failed") return;
      } catch {
        $("drawer-reanalyze-btn").disabled = false;
        return;
      }
      await new Promise((r) => setTimeout(r, 350));
    }
    $("drawer-reanalyze-btn").disabled = false;
  }

  async function renderInspectorNotes() {
    const body = $("notes-body");
    const statusSel = $("drawer-watch-status");
    if (!state.activeRepo) return;

    if (!state.user) {
      statusSel.classList.add("hidden");
      body.innerHTML = `
        <p class="dim-text">登录后可将仓库加入精读库，按账号隔离保存学习状态与 Markdown 笔记。</p>
        <div>
          <button class="btn btn-secondary btn-sm" id="drawer-login-cta" type="button">登录 / 注册</button>
        </div>
      `;
      $("drawer-login-cta").addEventListener("click", () => openAuthModal("login"));
      return;
    }

    const item = state.watchlistByRepo.get(state.activeRepo.full_name.toLowerCase());
    if (!item) {
      statusSel.classList.add("hidden");
      body.innerHTML = `
        <p class="dim-text">当前仓库尚未加入你的精读库。</p>
        <div>
          <button class="btn btn-secondary btn-sm" id="drawer-add-watch-cta" type="button">+ 加入精读库以记笔记</button>
        </div>
      `;
      $("drawer-add-watch-cta").addEventListener("click", () => handleBookmark(state.activeRepo.full_name));
      return;
    }

    statusSel.classList.remove("hidden");
    statusSel.value = item.study_status;
    statusSel.onchange = async () => {
      try {
        await api(`/api/watchlist/${item.id}`, {
          method: "PATCH",
          body: JSON.stringify({ study_status: statusSel.value }),
        });
        await refreshSessionAndWatchlist();
        if (state.view === "watchlist") renderWatchlist();
        showToast("精读状态已更新");
      } catch (err) {
        showToast(err.message);
      }
    };

    try {
      const res = await api(`/api/watchlist/${item.id}/notes`);
      const notes = res.items || [];
      body.innerHTML = `
        <form id="note-form" class="note-form">
          <input id="note-title-input" class="input" type="text" placeholder="笔记标题（如：事件循环与调度设计）" maxlength="120" />
          <textarea id="note-content-input" class="textarea" placeholder="记录源码入口、核心调用链或二开想法..." required></textarea>
          <div class="note-actions">
            <button class="btn btn-primary btn-sm" type="submit" id="note-save-btn">保存笔记</button>
            <button class="btn btn-secondary btn-sm hidden" type="button" id="note-cancel-edit">取消</button>
          </div>
        </form>
        ${notes.length ? `
          <div class="note-list" id="note-list">
            ${notes.map((n) => `
              <div class="note-card" data-note-id="${esc(n.id)}">
                <div class="note-head">
                  <strong>${esc(n.title)}</strong>
                  <div class="note-actions">
                    <button class="text-btn js-edit-note" type="button" data-id="${esc(n.id)}">编辑</button>
                    <button class="text-btn js-del-note" type="button" data-id="${esc(n.id)}">删除</button>
                  </div>
                </div>
                <pre class="note-body">${esc(n.content_md)}</pre>
              </div>
            `).join("")}
          </div>
        ` : `<div id="note-list" class="spec-mode">还没有记录笔记。</div>`}
      `;

      $("note-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const title = $("note-title-input").value.trim();
        const contentMd = $("note-content-input").value.trim();
        if (!contentMd) return;
        try {
          if (state.editingNoteId) {
            await api(`/api/notes/${state.editingNoteId}`, {
              method: "PATCH",
              body: JSON.stringify({ title, content_md: contentMd }),
            });
            showToast("笔记已更新");
          } else {
            await api(`/api/watchlist/${item.id}/notes`, {
              method: "POST",
              body: JSON.stringify({ title, content_md: contentMd }),
            });
            showToast("笔记已保存");
          }
          state.editingNoteId = null;
          await refreshSessionAndWatchlist();
          renderInspectorNotes();
        } catch (err) {
          showToast(err.message);
        }
      });

      $("note-cancel-edit").addEventListener("click", () => {
        state.editingNoteId = null;
        $("note-title-input").value = "";
        $("note-content-input").value = "";
        $("note-save-btn").textContent = "保存笔记";
        $("note-cancel-edit").classList.add("hidden");
      });

      body.querySelectorAll(".js-edit-note").forEach((btn) => {
        btn.addEventListener("click", () => {
          const id = Number(btn.getAttribute("data-id"));
          const target = notes.find((n) => n.id === id);
          if (!target) return;
          state.editingNoteId = id;
          $("note-title-input").value = target.title;
          $("note-content-input").value = target.content_md;
          $("note-save-btn").textContent = "更新笔记";
          $("note-cancel-edit").classList.remove("hidden");
        });
      });

      body.querySelectorAll(".js-del-note").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = Number(btn.getAttribute("data-id"));
          try {
            await api(`/api/notes/${id}`, { method: "DELETE" });
            await refreshSessionAndWatchlist();
            renderInspectorNotes();
            showToast("已删除笔记");
          } catch (err) {
            showToast(err.message);
          }
        });
      });
    } catch (err) {
      body.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
    }
  }

  function renderWatchlist() {
    const container = $("watchlist-container");
    const statsEl = $("watchlist-stats");

    if (!state.user) {
      statsEl.textContent = "按用户隔离持久化收藏与笔记";
      container.innerHTML = `
        <div class="empty-state-box">
          <div>登录后管理个人精读进度与源码笔记。</div>
          <button class="btn btn-primary btn-sm" id="wl-login-btn" type="button">登录 / 注册</button>
        </div>
      `;
      $("wl-login-btn").addEventListener("click", () => openAuthModal("login"));
      return;
    }

    const counts = { todo: 0, reading: 0, mastered: 0 };
    state.watchlist.forEach((item) => {
      if (item.study_status in counts) counts[item.study_status] += 1;
    });
    statsEl.textContent = `共 ${state.watchlist.length} 项 · 待精读 ${counts.todo} · 精读中 ${counts.reading} · 已吃透 ${counts.mastered}`;

    if (!state.watchlist.length) {
      container.innerHTML = `
        <div class="empty-state-box">
          <div>精读库为空，回到趋势雷达挑选项目开始分析。</div>
          <button class="btn btn-secondary btn-sm" id="back-radar-btn" type="button">浏览趋势榜单</button>
        </div>
      `;
      $("back-radar-btn").addEventListener("click", () => setView("radar"));
      return;
    }

    container.innerHTML = `
      <div class="wl-list">
        ${state.watchlist.map((item) => `
          <div class="wl-row" data-item-id="${esc(item.id)}">
            <div class="wl-info">
              <div class="row-name">${esc(item.full_name)}</div>
              <p class="row-desc">${esc(item.description || "")}</p>
              <div class="row-metrics">
                <span class="lang-item"><span class="lang-dot" style="background:${esc(langColor(item.language))}"></span>${esc(item.language || "Multi")}</span>
                <span>★ ${esc(formatStars(item.stars))}</span>
                <span>${esc(item.category || "Open Source")}</span>
                <span>${esc(item.notes_count || 0)} 条笔记</span>
              </div>
            </div>
            <div class="wl-controls">
              <select class="select select-sm js-wl-status" data-id="${esc(item.id)}" aria-label="精读状态">
                <option value="todo" ${item.study_status === "todo" ? "selected" : ""}>待精读</option>
                <option value="reading" ${item.study_status === "reading" ? "selected" : ""}>精读中</option>
                <option value="mastered" ${item.study_status === "mastered" ? "selected" : ""}>已吃透</option>
              </select>
              <button class="btn btn-secondary btn-sm js-wl-open" data-repo="${esc(item.full_name)}" type="button">在工作台查看</button>
              <button class="btn btn-danger btn-sm js-wl-del" data-id="${esc(item.id)}" type="button">移除</button>
            </div>
          </div>
        `).join("")}
      </div>
    `;

    container.querySelectorAll(".js-wl-status").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const id = Number(sel.getAttribute("data-id"));
        try {
          await api(`/api/watchlist/${id}`, {
            method: "PATCH",
            body: JSON.stringify({ study_status: sel.value }),
          });
          await refreshSessionAndWatchlist();
          renderTelemetry(state._lastSource || "cache");
          renderWatchlist();
          showToast("状态已更新");
        } catch (err) {
          showToast(err.message);
        }
      });
    });

    container.querySelectorAll(".js-wl-open").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fullName = btn.getAttribute("data-repo");
        const repoObj = state.repos.find((r) => r.full_name === fullName) || { full_name: fullName };
        setView("radar");
        selectRepository(repoObj, false, true);
      });
    });

    container.querySelectorAll(".js-wl-del").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-id"));
        try {
          await api(`/api/watchlist/${id}`, { method: "DELETE" });
          await refreshSessionAndWatchlist();
          renderTelemetry(state._lastSource || "cache");
          renderWatchlist();
          renderRepos();
          if (state.activeRepo) {
            renderInspectorHeaderAndAnalysis();
            renderInspectorNotes();
          }
          showToast("已从精读库移除");
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  function openAuthModal(mode = "login") {
    state.authMode = mode;
    $("auth-error").classList.add("hidden");
    $("auth-form").reset();
    switchAuthMode(mode);
    $("auth-modal").classList.remove("hidden");
    $("auth-username").focus();
  }

  function closeAuthModal() {
    $("auth-modal").classList.add("hidden");
  }

  function switchAuthMode(mode) {
    state.authMode = mode;
    const isReg = mode === "register";
    $("auth-modal-title").textContent = isReg ? "注册 TrendLens 账号" : "登录 TrendLens";
    $("auth-email-field").classList.toggle("hidden", !isReg);
    $("auth-submit-btn").textContent = isReg ? "注册并登录" : "登录";
    $("auth-password").setAttribute("autocomplete", isReg ? "new-password" : "current-password");
    document.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.getAttribute("data-auth-mode") === mode);
    });
  }

  function bindEvents() {
    $("theme-toggle").addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      applyTheme(current === "light" ? "dark" : "light");
    });

    $("nav-radar").addEventListener("click", () => setView("radar"));
    $("nav-watchlist").addEventListener("click", () => setView("watchlist"));
    $("mobile-back-btn").addEventListener("click", () => {
      $("radar-directory").classList.remove("mobile-detail-open");
    });

    let searchTimer = null;
    $("search-input").addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => loadTrending(false), 240);
    });
    $("language-select").addEventListener("change", () => loadTrending(false));
    $("since-select").addEventListener("change", () => loadTrending(true));

    $("sync-btn").addEventListener("click", async () => {
      $("sync-btn").disabled = true;
      try {
        const res = await api("/api/trending/sync", {
          method: "POST",
          body: JSON.stringify({
            language: $("language-select").value,
            since: $("since-select").value,
          }),
        });
        await loadTrending(false);
        showToast(`已同步 ${res.synced} 个仓库`);
      } catch (err) {
        showToast(err.message);
      } finally {
        $("sync-btn").disabled = false;
      }
    });

    $("custom-analyze-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const raw = $("custom-repo-input").value.trim();
      if (!raw) return;
      const cleaned = raw
        .replace(/^https?:\/\/github\.com\//i, "")
        .replace(/\/+$/, "")
        .replace(/\.git$/i, "");
      const parts = cleaned.split("/").filter(Boolean);
      if (parts.length < 2) {
        showToast("请输入 owner/repo 格式，例如 fastapi/fastapi");
        return;
      }
      const fullName = `${parts[0]}/${parts[1]}`;
      setView("radar");
      await selectRepository({ full_name: fullName }, true, true);
    });

    $("drawer-reanalyze-btn").addEventListener("click", () => {
      if (state.activeRepo) triggerAnalysisJob(state.activeRepo.full_name);
    });
    $("drawer-bookmark-btn").addEventListener("click", () => {
      if (state.activeRepo) handleBookmark(state.activeRepo.full_name);
    });

    $("close-auth-btn").addEventListener("click", closeAuthModal);
    document.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.addEventListener("click", () => switchAuthMode(tab.getAttribute("data-auth-mode")));
    });

    $("auth-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("auth-error").classList.add("hidden");
      const username = $("auth-username").value.trim();
      const password = $("auth-password").value;
      const email = $("auth-email").value.trim();
      const endpoint = state.authMode === "register" ? "/api/auth/register" : "/api/auth/login";
      const payload = state.authMode === "register"
        ? { username, email, password }
        : { username, password };

      try {
        const res = await api(endpoint, { method: "POST", body: JSON.stringify(payload) });
        state.token = res.access_token;
        localStorage.setItem(TOKEN_KEY, state.token);
        await refreshSessionAndWatchlist();
        closeAuthModal();
        renderTelemetry(state._lastSource || "cache");
        renderRepos();
        if (state.activeRepo) {
          renderInspectorHeaderAndAnalysis();
          renderInspectorNotes();
        }
        if (state.view === "watchlist") renderWatchlist();
        showToast(`已登录 @${res.user.username}`);
        if (state.pendingBookmarkRepo) {
          const target = state.pendingBookmarkRepo;
          state.pendingBookmarkRepo = null;
          await handleBookmark(target);
        }
      } catch (err) {
        $("auth-error").textContent = err.message;
        $("auth-error").classList.remove("hidden");
      }
    });
  }

  async function init() {
    applyTheme(localStorage.getItem(THEME_KEY) || "dark");
    bindEvents();
    if (demoBridge) {
      await demoBridge.init();
    }
    await Promise.all([loadHealth(), refreshSessionAndWatchlist()]);
    await loadTrending(false);
  }

  init();
})();
