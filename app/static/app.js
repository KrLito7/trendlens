(() => {
  const TOKEN_KEY = "trendlens_token";
  const THEME_KEY = "trendlens_theme";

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

  function showToast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  function applyTheme(theme) {
    const target = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", target);
    localStorage.setItem(THEME_KEY, target);
    $("theme-toggle").textContent = target === "dark" ? "浅色外观" : "深色外观";
  }

  async function api(path, options = {}) {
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
    if (state.user) {
      slot.innerHTML = `
        <span class="scope-text">@${esc(state.user.username)}</span>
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
    try {
      const h = await api("/api/health");
      const modeText = h.demo_mode ? "演示样本" : "实时抓取";
      const llmText = h.llm_configured ? "大模型" : "规则引擎";
      $("mode-pill").textContent = `${modeText} · ${llmText}`;
    } catch {
      $("mode-pill").textContent = "本地服务";
    }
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

    $("radar-status").textContent = "正在同步列表...";
    try {
      const data = await api(`/api/trending?${params.toString()}`);
      state.repos = data.items || [];
      state.categories = data.categories || {};
      renderCategoryLinks();
      renderRepos();

      const sourceLabel = data.source === "demo" ? "演示样本池" : "GitHub Trending";
      $("radar-status").textContent = `显示 ${state.repos.length} / ${data.total} 个仓库 · ${sourceLabel}`;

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

  function renderCategoryLinks() {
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
      `<button class="cat-link ${state.categoryFilter === "" ? "active" : ""}" data-category="" type="button">全部 (${totalAll || state.repos.length})</button>`,
      ...list.map((cat) => {
        const active = state.categoryFilter === cat ? "active" : "";
        return `<button class="cat-link ${active}" data-category="${esc(cat)}" type="button">${esc(cat)} (${esc(state.categories[cat])})</button>`;
      }),
    ];
    container.innerHTML = chips.join("");
    container.querySelectorAll(".cat-link").forEach((btn) => {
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
          <p>当前筛选条件下没有匹配的仓库。</p>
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

    grid.innerHTML = state.repos
      .map((repo) => {
        const selected =
          state.activeRepo &&
          state.activeRepo.full_name.toLowerCase() === repo.full_name.toLowerCase();
        const hasAnalysis = Boolean(repo.analysis && repo.analysis.what_it_does);
        const bookmarked = state.watchlistByRepo.has(repo.full_name.toLowerCase());
        const statusParts = [];
        if (hasAnalysis) statusParts.push("已拆解");
        if (bookmarked) statusParts.push("已收藏");

        const metaParts = [
          repo.category || "Open Source",
          repo.language || "Multi",
          `${formatStars(repo.stars)} stars`,
        ];
        if (repo.today_stars) metaParts.push(`+${repo.today_stars} today`);

        return `
          <button
            class="repo-row"
            type="button"
            role="option"
            aria-selected="${selected ? "true" : "false"}"
            data-repo="${esc(repo.full_name)}"
          >
            <div class="row-head">
              <span class="row-name">${esc(repo.full_name)}</span>
              ${statusParts.length ? `<span class="row-status">${esc(statusParts.join(" · "))}</span>` : ""}
            </div>
            <p class="row-desc">${esc(repo.description || "暂无项目简介")}</p>
            <div class="row-meta">${esc(metaParts.join(" · "))}</div>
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
      // Custom repository will be created on first analysis run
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

  function renderInspectorHeaderAndAnalysis() {
    const repo = state.activeRepo;
    if (!repo) return;
    $("drawer-category").textContent = repo.category || "开源仓库";
    const statsParts = [];
    if (repo.language) statsParts.push(repo.language);
    if (repo.stars !== undefined) statsParts.push(`${formatStars(repo.stars)} stars`);
    $("drawer-stats").textContent = statsParts.join(" · ");
    $("drawer-title").textContent = repo.full_name;
    $("drawer-desc").textContent =
      repo.description || "点击「生成架构拆解」拉取仓库上下文并产出四维报告。";
    $("drawer-github-link").href = safeUrl(repo.url || `https://github.com/${repo.full_name}`);

    const bookmarked = state.watchlistByRepo.has(repo.full_name.toLowerCase());
    $("drawer-bookmark-btn").textContent = bookmarked ? "已在精读库" : "加入精读库";

    const analysis = repo.analysis;
    const modeTag = $("analysis-mode-tag");
    const box = $("analysis-content");
    $("drawer-reanalyze-btn").textContent = analysis && analysis.what_it_does ? "重新拆解" : "生成架构拆解";

    if (!analysis || !analysis.what_it_does) {
      modeTag.textContent = "尚未分析";
      box.innerHTML = `<p class="dim-text">暂无缓存报告，点击上方「生成架构拆解」开始实时分析。</p>`;
      return;
    }

    modeTag.textContent = analysis.mode === "llm" ? `大模型 · ${analysis.model || "LLM"}` : "规则结构引擎";
    const entries = Array.isArray(analysis.entry_points) ? analysis.entry_points : [];
    const stack = Array.isArray(analysis.tech_stack) ? analysis.tech_stack : [];
    box.innerHTML = `
      <div class="analysis-list">
        <div class="dim-block">
          <h4>核心定位</h4>
          <p class="dim-text">${esc(analysis.what_it_does)}</p>
        </div>
        <div class="dim-block">
          <h4>系统架构与模块边界</h4>
          <p class="dim-text">${esc(analysis.architecture)}</p>
        </div>
        <div class="dim-block">
          <h4>技术选型取舍</h4>
          <p class="dim-text">${esc(analysis.tradeoffs)}</p>
        </div>
        <div class="dim-block">
          <h4>二开与贡献切入点</h4>
          <ul class="dim-list">
            ${entries.map((item) => `<li>${esc(item)}</li>`).join("")}
          </ul>
          ${stack.length ? `<div class="stack-line">技术栈：${esc(stack.join(" · "))}</div>` : ""}
        </div>
      </div>
    `;
  }

  async function triggerAnalysisJob(fullName) {
    closeSseStream();
    $("sse-box").classList.remove("hidden");
    $("sse-status-text").textContent = "正在创建分析任务...";
    $("sse-percent").textContent = "5%";
    $("sse-progress-bar").style.width = "5%";
    $("sse-step-msg").textContent = "已入队";
    $("drawer-reanalyze-btn").disabled = true;

    try {
      const res = await api("/api/repos/analyze", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName }),
      });
      const job = res.job;
      subscribeToJobEvents(job.id, fullName);
    } catch (err) {
      $("sse-status-text").textContent = "分析触发失败";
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
      running: "正在拆解",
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
        <p class="dim-text">登录后可将仓库加入精读库，并持久化保存源码学习笔记。</p>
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
          <button class="btn btn-secondary btn-sm" id="drawer-add-watch-cta" type="button">加入精读库以记笔记</button>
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
          <textarea id="note-content-input" class="textarea" placeholder="记录源码入口、核心调用链或二次开发切入点..." required></textarea>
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
        ` : `<div id="note-list" class="meta-muted">还没有记录笔记。</div>`}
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
      statsEl.textContent = "按用户隔离的个人精读清单";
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
          <div>精读库为空，回到趋势榜单挑一个仓库开始分析。</div>
          <button class="btn btn-secondary btn-sm" id="back-radar-btn" type="button">浏览趋势榜单</button>
        </div>
      `;
      $("back-radar-btn").addEventListener("click", () => setView("radar"));
      return;
    }

    container.innerHTML = `
      <div class="directory-index">
        ${state.watchlist.map((item) => `
          <div class="watchlist-row-wrap" data-item-id="${esc(item.id)}">
            <div class="watchlist-info">
              <div class="row-name">
                <a class="text-link" href="${esc(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer">${esc(item.full_name)}</a>
              </div>
              <p class="row-desc">${esc(item.description || "")}</p>
              <div class="row-meta">${esc(item.category || "Open Source")} · ${esc(item.language || "Multi")} · ${esc(formatStars(item.stars))} stars · ${esc(item.notes_count || 0)} 条笔记</div>
            </div>
            <div class="watchlist-controls">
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
    $("auth-submit-btn").textContent = isReg ? "注册并登录" : "确认登录";
    $("auth-password").setAttribute("autocomplete", isReg ? "new-password" : "current-password");
    document.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.getAttribute("data-auth-mode") === mode);
    });
  }

  function bindEvents() {
    $("theme-toggle").addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      applyTheme(current === "dark" ? "light" : "dark");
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
    applyTheme(localStorage.getItem(THEME_KEY) || "light");
    bindEvents();
    await Promise.all([loadHealth(), refreshSessionAndWatchlist()]);
    await loadTrending(false);
  }

  init();
})();
