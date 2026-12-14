// ============================================================================
// 中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)
// ライセンス認証ゲート・透かし・コピー抑止・管理者キー即時発行 UI (JMA2.)
// ============================================================================
window.JMA2License = (function () {
  "use strict";

  const MODULE_OPTIONS = [
    { id: "elevator", label: "エレベーター" },
    { id: "balance", label: "バランス天秤" },
    { id: "graph_shooter", label: "グラフレーザー" },
    { id: "algebra_drop", label: "どうるいこう合体" },
    { id: "geometry_bridge", label: "図形ブリッジ" },
    { id: "boss_rpg", label: "計算ダンジョン" },
    { id: "gacha", label: "キャラガチャ図鑑" },
    { id: "revenge", label: "リベンジ道場" },
    { id: "leaderboard", label: "ランキング" }
  ];

  let status = {
    protectedMode: false,
    authorized: true,
    licenseValid: false,
    reasonCode: "DEV_MODE",
    message: "",
    machineId: "",
    antiCopyUi: false,
    watermark: false,
    watermarkText: "",
    allowedModules: ["all"],
    license: null,
    daysRemaining: null,
    launchesRemaining: null,
    launchesUsed: 0
  };

  let antiCopyListenersBound = false;
  let wmObserver = null;
  let escBound = false;

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function extractStatusPayload(data) {
    if (!data || typeof data !== "object") return null;
    if (data.licenseStatus && typeof data.licenseStatus === "object") return data.licenseStatus;
    if (data.status && typeof data.status === "object") return data.status;
    if (
      "protectedMode" in data ||
      "authorized" in data ||
      "licenseValid" in data ||
      "machineId" in data ||
      "protected_mode" in data
    ) {
      return {
        protectedMode: data.protectedMode ?? data.protected_mode ?? false,
        authorized: data.authorized ?? true,
        licenseValid: data.licenseValid ?? data.license_valid ?? false,
        reasonCode: data.reasonCode ?? data.reason_code ?? "DEV_MODE",
        message: data.message ?? "",
        machineId: data.machineId ?? data.machine_id ?? "",
        antiCopyUi: data.antiCopyUi ?? data.anti_copy_ui ?? false,
        watermark: data.watermark ?? false,
        watermarkText: data.watermarkText ?? data.watermark_text ?? "",
        allowedModules: data.allowedModules ?? data.allowed_modules ?? ["all"],
        license: data.license ?? null,
        daysRemaining: data.daysRemaining ?? data.days_remaining ?? null,
        launchesRemaining: data.launchesRemaining ?? data.launches_remaining ?? null,
        launchesUsed: data.launchesUsed ?? data.launches_used ?? 0
      };
    }
    return null;
  }

  function ensureBaseStyles() {
    if (document.getElementById("jma2-license-ui-style")) return;
    const style = document.createElement("style");
    style.id = "jma2-license-ui-style";
    style.textContent = `
      .jma2-lic-gate-wrap {
        max-width: 640px;
        margin: 2rem auto;
        padding: 0 0.75rem;
      }
      .jma2-lic-card {
        background: var(--bg-surface, #ffffff);
        color: var(--ink-primary, #0f172a);
        border: 2px solid var(--accent, #0284c7);
        border-radius: var(--radius-lg, 16px);
        box-shadow: var(--shadow-lg, 0 12px 32px rgba(15, 23, 42, 0.12));
        padding: 1.75rem;
      }
      .jma2-lic-panel {
        background: var(--bg-subtle, #f3efe4);
        border: 1px solid var(--border-subtle, #e4decb);
        border-radius: var(--radius-md, 12px);
        padding: 0.95rem 1.05rem;
      }
      .jma2-lic-box {
        background: var(--bg-surface, #ffffff);
        border: 1px solid var(--border-subtle, #e4decb);
        border-radius: var(--radius-md, 12px);
        padding: 1rem;
      }
      .jma2-lic-admin-box {
        background: var(--accent-soft, #e0f2fe);
        border: 2px solid var(--accent-border, #7dd3fc);
        border-radius: var(--radius-md, 12px);
        padding: 1rem;
      }
      .jma2-lic-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 700;
        line-height: 1.3;
      }
      .jma2-lic-badge-accent {
        background: var(--accent-soft, #e0f2fe);
        color: var(--accent, #0284c7);
        border: 1px solid var(--accent-border, #7dd3fc);
      }
      .jma2-lic-badge-success {
        background: var(--success-soft, #d1fae5);
        color: var(--success, #059669);
        border: 1px solid var(--success-border, #6ee7b7);
      }
      .jma2-lic-badge-danger {
        background: var(--danger-soft, #fee2e2);
        color: var(--danger, #dc2626);
        border: 1px solid var(--danger-border, #fca5a5);
      }
      .jma2-lic-input,
      .jma2-lic-select,
      .jma2-lic-textarea {
        width: 100%;
        padding: 0.55rem 0.75rem;
        border-radius: var(--radius-sm, 8px);
        border: 1px solid var(--border-strong, #cbd5e1);
        background: var(--bg-page, #fbf9f3);
        color: var(--ink-primary, #0f172a);
        font-family: inherit;
        font-size: 0.9rem;
      }
      .jma2-lic-textarea {
        font-family: var(--font-mono, ui-monospace, monospace);
        font-size: 0.82rem;
        resize: vertical;
      }
      .jma2-lic-code {
        font-family: var(--font-mono, ui-monospace, monospace);
        background: var(--bg-code, #f1ede2);
        color: var(--accent, #0284c7);
        padding: 0.14rem 0.45rem;
        border-radius: 6px;
        font-weight: 700;
      }
      .jma2-lic-modal-backdrop {
        position: fixed;
        inset: 0;
        z-index: 95;
        background: rgba(15, 23, 42, 0.58);
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 1rem;
      }
      .jma2-lic-modal-backdrop[hidden] {
        display: none;
      }
      .jma2-lic-modal-dialog {
        width: 100%;
        max-width: 700px;
        max-height: 90vh;
        display: flex;
        flex-direction: column;
        background: var(--bg-surface, #ffffff);
        color: var(--ink-primary, #0f172a);
        border: 1px solid var(--border-subtle, #e4decb);
        border-radius: var(--radius-lg, 16px);
        box-shadow: var(--shadow-lg, 0 12px 32px rgba(15, 23, 42, 0.2));
        overflow: hidden;
      }
      .jma2-lic-modal-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 1rem 1.25rem;
        border-bottom: 1px solid var(--border-subtle, #e4decb);
        background: var(--bg-subtle, #f3efe4);
      }
      .jma2-lic-modal-header h2 {
        margin: 0;
        font-size: 1.05rem;
        font-weight: 800;
      }
      .jma2-lic-modal-body {
        padding: 1.15rem 1.25rem;
        overflow-y: auto;
        display: grid;
        gap: 0.95rem;
      }
      .jma2-lic-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
        gap: 0.65rem;
      }
      .jma2-lic-field label {
        display: block;
        font-size: 0.76rem;
        font-weight: 700;
        color: var(--ink-secondary, #475569);
        margin-bottom: 0.25rem;
      }
      .jma2-lic-mod-checks {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem 0.85rem;
        margin-top: 0.35rem;
        font-size: 0.82rem;
      }
      .jma2-lic-mod-checks label {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        cursor: pointer;
        font-weight: 600;
      }
      .jma2-lic-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.35rem;
        padding: 0.5rem 0.9rem;
        border-radius: var(--radius-sm, 8px);
        border: 1px solid var(--border-strong, #cbd5e1);
        background: var(--bg-surface, #ffffff);
        color: var(--ink-primary, #0f172a);
        font-size: 0.86rem;
        font-weight: 700;
        cursor: pointer;
        transition: background-color 0.14s, border-color 0.14s;
      }
      .jma2-lic-btn:hover {
        background: var(--bg-hover, #eae5d7);
      }
      .jma2-lic-btn-primary {
        background: var(--accent, #0284c7);
        border-color: var(--accent, #0284c7);
        color: #ffffff;
      }
      .jma2-lic-btn-primary:hover {
        background: var(--accent-hover, #0369a1);
        border-color: var(--accent-hover, #0369a1);
      }
      html[data-theme="dark"] .jma2-lic-btn-primary {
        color: #0f172a;
      }
      .jma2-lic-btn-warm {
        background: var(--warm, #ea580c);
        border-color: var(--warm, #ea580c);
        color: #ffffff;
      }
      .jma2-lic-btn-warm:hover {
        background: var(--warm-hover, #c2410c);
      }
      html[data-theme="dark"] .jma2-lic-btn-warm {
        color: #0f172a;
      }
      .jma2-lic-btn-danger {
        background: transparent;
        border-color: var(--danger-border, #fca5a5);
        color: var(--danger, #dc2626);
      }
      .jma2-lic-btn-danger:hover {
        background: var(--danger-soft, #fee2e2);
      }
      .jma2-lic-btn-sm {
        padding: 0.36rem 0.72rem;
        font-size: 0.8rem;
      }
      .jma2-lic-btn-lg {
        padding: 0.72rem 1.1rem;
        font-size: 0.96rem;
      }
    `;
    document.head.appendChild(style);
  }

  function ensureHeaderButton() {
    const btn = document.getElementById("btn-license-status");
    if (btn && !btn.dataset.jma2LicBound) {
      btn.dataset.jma2LicBound = "1";
      btn.addEventListener("click", function () {
        openModal();
      });
    }
    return btn;
  }

  function updateHeaderLicensePill() {
    const btn = ensureHeaderButton();
    if (btn) {
      const labelEl = btn.querySelector("#jma2-lic-btn-label");
      let text = "ライセンス";
      let title = "ライセンス状態・配布キー管理";

      if (status.licenseValid && status.license) {
        const rem = status.daysRemaining != null ? ` (残${status.daysRemaining}日)` : "";
        text = `${status.license.licensee || "認証済"}${rem}`;
        title = `ライセンスID: ${status.license.licenseId || "-"} / 端末ID: ${status.machineId || "-"}`;
      } else if (status.protectedMode) {
        text = "未認証";
        title = "ライセンスキーの認証が必要です";
      }

      if (labelEl) {
        labelEl.textContent = text;
      } else {
        btn.textContent = (status.protectedMode && !status.licenseValid ? "🔒 " : "🔐 ") + text;
      }
      btn.title = title;
    }

    const zipBtn = document.getElementById("btn-download-zip");
    if (zipBtn) {
      if (status.protectedMode) {
        zipBtn.style.display = "none";
        zipBtn.setAttribute("aria-hidden", "true");
      } else if (zipBtn.getAttribute("aria-hidden") === "true") {
        zipBtn.style.display = "";
        zipBtn.removeAttribute("aria-hidden");
      }
    }
  }

  function mountWatermark() {
    const existing = document.getElementById("jma2-watermark-layer");
    if (!status.watermark || !status.watermarkText) {
      if (existing) existing.remove();
      if (wmObserver) {
        wmObserver.disconnect();
        wmObserver = null;
      }
      return;
    }

    const createLayer = function () {
      if (!document.body) return;
      const layer = document.createElement("div");
      layer.id = "jma2-watermark-layer";
      layer.setAttribute("aria-hidden", "true");
      layer.style.cssText = [
        "position:fixed",
        "inset:0",
        "pointer-events:none",
        "z-index:9990",
        "overflow:hidden",
        "opacity:0.06",
        "user-select:none",
        "display:grid",
        "grid-template-columns:repeat(3, 1fr)",
        "gap:90px 40px",
        "padding:40px",
        "transform:rotate(-22deg) scale(1.25)"
      ].join(";");
      const txt = escapeHtml(status.watermarkText);
      layer.innerHTML = Array.from({ length: 18 }, function () {
        return `<div style="font-size:13px;font-weight:800;font-family:var(--font-mono,monospace);color:var(--ink-primary,#0f172a);white-space:nowrap;text-align:center;">${txt}</div>`;
      }).join("");
      document.body.appendChild(layer);
    };

    if (!existing) createLayer();

    if (!wmObserver && typeof MutationObserver !== "undefined" && document.body) {
      wmObserver = new MutationObserver(function () {
        if (status.watermark && status.watermarkText && !document.getElementById("jma2-watermark-layer")) {
          createLayer();
        }
      });
      wmObserver.observe(document.body, { childList: true });
    }
  }

  function applyProtectionLayers() {
    mountWatermark();
    updateHeaderLicensePill();

    const shouldProtect = Boolean(status.protectedMode && status.antiCopyUi);
    const existingStyle = document.getElementById("jma2-anticopy-style");

    if (!shouldProtect) {
      if (existingStyle) existingStyle.remove();
      if (document.body) document.body.classList.remove("jma2-protected");
      return;
    }

    if (!existingStyle) {
      const style = document.createElement("style");
      style.id = "jma2-anticopy-style";
      style.textContent = `
        body.jma2-protected { -webkit-user-select: none; user-select: none; }
        body.jma2-protected input, body.jma2-protected textarea, body.jma2-protected select {
          -webkit-user-select: text;
          user-select: text;
        }
        @media print {
          body.jma2-protected * { display: none !important; }
          body.jma2-protected::after {
            content: "このアプリはライセンス保護モードにより印刷が制限されています。";
            display: block;
            padding: 40px;
            font-size: 18px;
            color: #0f172a;
          }
        }
      `;
      document.head.appendChild(style);
    }

    if (document.body) {
      document.body.classList.add("jma2-protected");
    }

    if (!antiCopyListenersBound) {
      antiCopyListenersBound = true;

      document.addEventListener("contextmenu", function (e) {
        if (!(status.protectedMode && status.antiCopyUi)) return;
        const tag = (e.target && e.target.tagName ? e.target.tagName : "").toLowerCase();
        if (tag !== "input" && tag !== "textarea") {
          e.preventDefault();
        }
      });

      document.addEventListener("keydown", function (e) {
        if (!(status.protectedMode && status.antiCopyUi)) return;
        const k = (e.key || "").toLowerCase();
        const ctrl = e.ctrlKey || e.metaKey;
        if (ctrl && (k === "s" || k === "u" || k === "p")) {
          e.preventDefault();
        }
        if ((ctrl && e.shiftKey && (k === "i" || k === "j" || k === "c")) || e.key === "F12") {
          e.preventDefault();
        }
      });
    }
  }

  function setStatus(newStatus) {
    if (newStatus && typeof newStatus === "object") {
      status = Object.assign({}, status, newStatus);
    }
    applyProtectionLayers();
    return status;
  }

  function getStatus() {
    return status;
  }

  function isModuleAllowed(mod) {
    if (!status.protectedMode) return true;
    if (!status.authorized) return false;
    const mods = Array.isArray(status.allowedModules) ? status.allowedModules : [];
    return mods.includes("all") || mods.includes(mod);
  }

  async function init() {
    ensureBaseStyles();
    try {
      const res = await fetch("/api/license/status", { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        const parsed = extractStatusPayload(data);
        if (parsed) {
          setStatus(parsed);
          return status;
        }
      }
    } catch (_err) {
      // Fallback gracefully when license API is unavailable
    }
    applyProtectionLayers();
    return status;
  }

  function renderLockGate(container) {
    ensureBaseStyles();
    const target =
      typeof container === "string"
        ? document.querySelector(container)
        : container || document.getElementById("app-main") || document.body;
    if (!target) return;

    const reasonBadges = {
      NOT_ACTIVATED: "🔑 初回ライセンス認証が必要です",
      EXPIRED: "⏰ 利用期限が終了しています",
      MACHINE_MISMATCH: "💻 別端末ロック（コピー不可）",
      COPIED_OR_TAMPERED: "🛡️ コピーまたはファイル改ざんを検知",
      CLOCK_ROLLBACK: "🕒 PC時計の巻き戻しを検知",
      LAUNCH_LIMIT_EXCEEDED: "🔢 起動回数の上限に達しました",
      REVOKED: "🚫 このライセンスは無効化されています"
    };
    const badgeTxt = reasonBadges[status.reasonCode] || "🔒 ライセンス認証が必要です";

    target.innerHTML = `
      <div class="jma2-lic-gate-wrap">
        <div class="jma2-lic-card">
          <div style="text-align:center; margin-bottom:1.15rem;">
            <div style="font-size:2.8rem; line-height:1; margin-bottom:0.5rem;">🔐</div>
            <span class="jma2-lic-badge jma2-lic-badge-danger">${escapeHtml(badgeTxt)}</span>
            <h2 style="margin:0.65rem 0 0.4rem; font-size:1.35rem; font-weight:800;">
              中学数学アーケード Vol.2 ライセンス認証
            </h2>
            <p style="margin:0; font-size:0.9rem; color:var(--ink-secondary,#475569); line-height:1.6;">
              ${escapeHtml(status.message || "有効なライセンスキーを入力してアクティベーションしてください。")}
            </p>
          </div>

          <div class="jma2-lic-panel" style="margin-bottom:1rem;">
            <div style="font-size:0.78rem; font-weight:700; color:var(--ink-muted,#64748b); margin-bottom:0.4rem;">
              このPCの端末ID（PC専用キー発行時に管理者へお伝えください）
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:0.6rem; flex-wrap:wrap;">
              <code id="jma2-lic-gate-mid" class="jma2-lic-code" style="font-size:1.05rem; letter-spacing:0.05em;">
                ${escapeHtml(status.machineId || "---")}
              </code>
              <button type="button" id="jma2-lic-copy-mid" class="jma2-lic-btn jma2-lic-btn-sm">📋 端末IDをコピー</button>
            </div>
          </div>

          <div style="display:grid; gap:0.65rem;">
            <label for="jma2-lic-gate-input" style="font-size:0.85rem; font-weight:700;">
              ライセンスキー（<code class="jma2-lic-code">JMA2.〜</code>）
            </label>
            <textarea
              id="jma2-lic-gate-input"
              class="jma2-lic-textarea"
              rows="3"
              placeholder="JMA2.xxxxxxxxxxxx.yyyyyyyyyyyy"
            ></textarea>
            <div id="jma2-lic-gate-err" style="font-size:0.84rem; font-weight:700; color:var(--danger,#dc2626); min-height:1.25rem;"></div>
            <button type="button" id="jma2-lic-gate-submit" class="jma2-lic-btn jma2-lic-btn-primary jma2-lic-btn-lg" style="width:100%;">
              🔓 ライセンスを認証して開始する
            </button>
          </div>

          <div style="margin-top:1rem; padding-top:0.8rem; border-top:1px solid var(--border-subtle,#e4decb); font-size:0.78rem; color:var(--ink-muted,#64748b); line-height:1.6;">
            ・本アプリは端末固有暗号化・期限保護・時計改ざん検知によって保護されています。<br>
            ・他PCへコピーしても起動できません。新しいキーが必要な場合は管理者へお問い合わせください。
          </div>
        </div>
      </div>
    `;

    const copyBtn = target.querySelector("#jma2-lic-copy-mid");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        if (navigator.clipboard) {
          navigator.clipboard.writeText(status.machineId || "").catch(function () {});
        }
        copyBtn.textContent = "✅ コピーしました";
        setTimeout(function () {
          copyBtn.textContent = "📋 端末IDをコピー";
        }, 1500);
      });
    }

    const submitBtn = target.querySelector("#jma2-lic-gate-submit");
    if (submitBtn) {
      submitBtn.addEventListener("click", async function () {
        const inp = target.querySelector("#jma2-lic-gate-input");
        const errEl = target.querySelector("#jma2-lic-gate-err");
        const key = (inp && inp.value ? inp.value : "").trim();
        if (!key) {
          if (errEl) errEl.textContent = "ライセンスキーを入力してください。";
          return;
        }
        if (errEl) errEl.textContent = "認証中...";
        submitBtn.disabled = true;
        try {
          const res = await fetch("/api/license/activate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ key: key })
          });
          const data = await res.json();
          if (!res.ok || data.ok === false) {
            if (errEl) errEl.textContent = "⚠️ " + (data.error || "認証に失敗しました。");
            submitBtn.disabled = false;
            return;
          }
          const updated = extractStatusPayload(data);
          if (updated) setStatus(updated);
          window.location.reload();
        } catch (err) {
          if (errEl) errEl.textContent = "⚠️ 通信エラー: " + String(err);
          submitBtn.disabled = false;
        }
      });
    }
  }

  function ensureModalElement() {
    let modal = document.getElementById("jma2-license-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "jma2-license-modal";
      modal.className = "jma2-lic-modal-backdrop";
      modal.hidden = true;
      modal.innerHTML = `
        <div class="jma2-lic-modal-dialog" role="dialog" aria-modal="true" aria-labelledby="jma2-lic-modal-title">
          <div class="jma2-lic-modal-header">
            <h2 id="jma2-lic-modal-title">🔐 ライセンス管理・配布保護 (JMA2)</h2>
            <button type="button" class="modal-close-btn" id="jma2-lic-modal-close" aria-label="閉じる">✕</button>
          </div>
          <div class="jma2-lic-modal-body" id="jma2-license-modal-body"></div>
        </div>
      `;
      document.body.appendChild(modal);

      modal.addEventListener("click", function (e) {
        if (e.target === modal) closeModal();
      });
      const closeBtn = modal.querySelector("#jma2-lic-modal-close");
      if (closeBtn) closeBtn.addEventListener("click", function () { closeModal(); });
    }

    if (!escBound) {
      escBound = true;
      document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") {
          const m = document.getElementById("jma2-license-modal");
          if (m && !m.hidden) closeModal();
        }
      });
    }
    return modal;
  }

  function closeModal() {
    const modal = document.getElementById("jma2-license-modal");
    if (!modal) return;
    modal.hidden = true;
  }

  function openModal() {
    ensureBaseStyles();
    const modal = ensureModalElement();
    const body = modal.querySelector("#jma2-license-modal-body");
    if (!body) return;
    renderLicenseModalBody(body);
    modal.hidden = false;
  }

  function renderLicenseModalBody(body) {
    const lic = status.license;
    const isAdminDev = !status.protectedMode;

    const badgeClass = status.licenseValid
      ? "jma2-lic-badge-success"
      : status.protectedMode
        ? "jma2-lic-badge-danger"
        : "jma2-lic-badge-accent";
    const badgeLabel = status.licenseValid
      ? "✅ 正規ライセンス認証済み"
      : status.protectedMode
        ? "🔒 未認証"
        : "🐍 開発・管理者モード（制限なし）";

    const modChecksHtml = MODULE_OPTIONS.map(function (m) {
      return `<label><input type="checkbox" class="jma2-iss-mod-cb" value="${m.id}" disabled> ${escapeHtml(m.label)} (${m.id})</label>`;
    }).join("");

    body.innerHTML = `
      <div class="jma2-lic-panel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.55rem;">
          <span style="font-size:0.84rem; font-weight:800;">現在のライセンス状態</span>
          <span class="jma2-lic-badge ${badgeClass}">${badgeLabel}</span>
        </div>
        <div style="display:grid; gap:0.35rem; font-size:0.86rem;">
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:0.45rem;">
            <strong>このPCの端末ID：</strong>
            <code class="jma2-lic-code">${escapeHtml(status.machineId || "---")}</code>
            <button type="button" id="jma2-lic-m-copy-mid" class="jma2-lic-btn jma2-lic-btn-sm">コピー</button>
          </div>
          ${lic ? `
            <div><strong>使用者・団体名：</strong>${escapeHtml(lic.licensee || "-")}（ID: <code class="jma2-lic-code">${escapeHtml(lic.licenseId || "-")}</code> / プラン: <strong>${escapeHtml(lic.plan || "-")}</strong>）</div>
            <div><strong>有効期限：</strong>${lic.expiresAt ? `${escapeHtml(lic.expiresAt)}（残り ${status.daysRemaining != null ? status.daysRemaining : "-"} 日）` : "無期限"}</div>
            <div><strong>起動回数：</strong>${status.launchesUsed || 0}回${lic.maxLaunches ? ` / 上限 ${lic.maxLaunches}回（残 ${status.launchesRemaining != null ? status.launchesRemaining : "-"}回）` : "（無制限）"}</div>
            <div><strong>PCコピー防止：</strong>${lic.machineLocked ? "🔒 ON（このPC専用ロック）" : "OFF"} ／ <strong>許可モジュール：</strong>${escapeHtml((lic.modules || ["all"]).join(", "))}</div>
            ${lic.note ? `<div><strong>メモ：</strong>${escapeHtml(lic.note)}</div>` : ""}
          ` : `<div style="color:var(--ink-muted,#64748b);">${escapeHtml(status.message || "ライセンス未登録（通常モードでは全機能・ZIP保存が利用できます）")}</div>`}
        </div>
      </div>

      <div class="jma2-lic-box">
        <div style="font-size:0.92rem; font-weight:800; margin-bottom:0.5rem;">🔑 ライセンスキーを登録 / 切替</div>
        <textarea
          id="jma2-lic-m-key-input"
          class="jma2-lic-textarea"
          rows="2"
          placeholder="JMA2.xxxxxxxxxxxx.yyyyyyyyyyyy"
          style="margin-bottom:0.5rem;"
        ></textarea>
        <div id="jma2-lic-m-msg" style="font-size:0.82rem; font-weight:700; min-height:1.1rem; margin-bottom:0.5rem;"></div>
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
          ${status.licenseValid
            ? '<button type="button" id="jma2-lic-m-deactivate" class="jma2-lic-btn jma2-lic-btn-danger jma2-lic-btn-sm">ライセンス登録を解除</button>'
            : "<span></span>"}
          <button type="button" id="jma2-lic-m-activate" class="jma2-lic-btn jma2-lic-btn-primary jma2-lic-btn-sm">🔓 認証・適用する</button>
        </div>
      </div>

      ${isAdminDev ? `
        <div class="jma2-lic-admin-box">
          <div style="font-size:0.92rem; font-weight:800; color:var(--accent,#0284c7); margin-bottom:0.3rem;">
            🛡️ 管理者専用：配布用ライセンスキー即時発行（※保護モード・配布版では封印されます）
          </div>
          <p style="margin:0 0 0.7rem; font-size:0.8rem; color:var(--ink-secondary,#475569);">
            生徒・学校向けの期限付き・PC固有ロック・体験版キー（<code class="jma2-lic-code">JMA2.〜</code>）を発行できます。
          </p>

          <div class="jma2-lic-grid" style="margin-bottom:0.65rem;">
            <div class="jma2-lic-field">
              <label for="jma2-iss-name">使用者・学校名</label>
              <input id="jma2-iss-name" class="jma2-lic-input" type="text" value="サンプル中学校 数学科">
            </div>
            <div class="jma2-lic-field">
              <label for="jma2-iss-plan">プラン</label>
              <select id="jma2-iss-plan" class="jma2-lic-select">
                <option value="school">school（学校・教室）</option>
                <option value="student">student（個人・生徒）</option>
                <option value="trial">trial（体験版）</option>
                <option value="master">master（管理者）</option>
              </select>
            </div>
            <div class="jma2-lic-field">
              <label for="jma2-iss-expires">有効期限（固定日 YYYY-MM-DD）</label>
              <input id="jma2-iss-expires" class="jma2-lic-input" type="date" value="2027-03-31">
            </div>
            <div class="jma2-lic-field">
              <label for="jma2-iss-trial">初回起動からN日間（体験版）</label>
              <input id="jma2-iss-trial" class="jma2-lic-input" type="number" min="1" placeholder="例: 14（空欄なら無効）">
            </div>
            <div class="jma2-lic-field">
              <label for="jma2-iss-launches">最大起動回数</label>
              <input id="jma2-iss-launches" class="jma2-lic-input" type="number" min="1" placeholder="例: 20（空欄なら無制限）">
            </div>
            <div class="jma2-lic-field">
              <label for="jma2-iss-machine">指定PC端末ID（空欄=初回PCロック）</label>
              <input id="jma2-iss-machine" class="jma2-lic-input" type="text" placeholder="PC-XXXX-XXXX-XXXX">
            </div>
          </div>

          <div class="jma2-lic-field" style="margin-bottom:0.65rem;">
            <label for="jma2-iss-note">管理メモ（任意）</label>
            <input id="jma2-iss-note" class="jma2-lic-input" type="text" placeholder="例: 2026年度 1年A組配布分">
          </div>

          <div style="margin-bottom:0.7rem; font-size:0.82rem;">
            <div style="display:flex; gap:0.85rem; flex-wrap:wrap; align-items:center; margin-bottom:0.45rem;">
              <label style="display:inline-flex; align-items:center; gap:0.3rem; cursor:pointer; font-weight:600;">
                <input id="jma2-iss-bind" type="checkbox" checked> 初回起動PCに自動ロック（コピー禁止）
              </label>
              <label style="display:inline-flex; align-items:center; gap:0.3rem; cursor:pointer; font-weight:600;">
                <input id="jma2-iss-wm" type="checkbox" checked> 画面透かし（ウォーターマーク）ON
              </label>
            </div>
            <div>
              <label style="display:inline-flex; align-items:center; gap:0.3rem; cursor:pointer; font-weight:700;">
                <input id="jma2-iss-mod-all" type="checkbox" checked> 全モジュール開放 (all)
              </label>
              <div class="jma2-lic-mod-checks" id="jma2-iss-mod-list">${modChecksHtml}</div>
            </div>
          </div>

          <button type="button" id="jma2-iss-generate" class="jma2-lic-btn jma2-lic-btn-warm jma2-lic-btn-sm">
            🔑 ライセンスキーを発行する
          </button>
          <div id="jma2-iss-err" style="font-size:0.82rem; font-weight:700; color:var(--danger,#dc2626); margin-top:0.4rem;"></div>

          <div id="jma2-iss-output-wrap" style="display:none; margin-top:0.65rem;">
            <textarea id="jma2-iss-output" class="jma2-lic-textarea" rows="3" readonly></textarea>
            <div style="display:flex; gap:0.5rem; flex-wrap:wrap; margin-top:0.45rem;">
              <button type="button" id="jma2-iss-copy" class="jma2-lic-btn jma2-lic-btn-primary jma2-lic-btn-sm">📋 キーをコピー</button>
              <button type="button" id="jma2-iss-test-apply" class="jma2-lic-btn jma2-lic-btn-sm">▶ このPCでそのまま適用テスト</button>
            </div>
          </div>
        </div>
      ` : ""}
    `;

    const copyMidBtn = body.querySelector("#jma2-lic-m-copy-mid");
    if (copyMidBtn) {
      copyMidBtn.addEventListener("click", function () {
        if (navigator.clipboard) {
          navigator.clipboard.writeText(status.machineId || "").catch(function () {});
        }
        copyMidBtn.textContent = "コピー済";
        setTimeout(function () { copyMidBtn.textContent = "コピー"; }, 1200);
      });
    }

    const activateBtn = body.querySelector("#jma2-lic-m-activate");
    if (activateBtn) {
      activateBtn.addEventListener("click", async function () {
        const keyInp = body.querySelector("#jma2-lic-m-key-input");
        const key = (keyInp ? keyInp.value : "").trim();
        const msgEl = body.querySelector("#jma2-lic-m-msg");
        if (!key) {
          if (msgEl) msgEl.innerHTML = '<span style="color:var(--danger,#dc2626);">キーを入力してください。</span>';
          return;
        }
        if (msgEl) msgEl.textContent = "認証中...";
        try {
          const res = await fetch("/api/license/activate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ key: key })
          });
          const data = await res.json();
          if (!res.ok || data.ok === false) {
            if (msgEl) {
              msgEl.innerHTML = `<span style="color:var(--danger,#dc2626);">⚠️ ${escapeHtml(data.error || "認証に失敗しました。")}</span>`;
            }
            return;
          }
          const updated = extractStatusPayload(data);
          if (updated) setStatus(updated);
          if (status.protectedMode) {
            window.location.reload();
          } else {
            renderLicenseModalBody(body);
          }
        } catch (err) {
          if (msgEl) {
            msgEl.innerHTML = `<span style="color:var(--danger,#dc2626);">⚠️ 通信エラー: ${escapeHtml(String(err))}</span>`;
          }
        }
      });
    }

    const deactivateBtn = body.querySelector("#jma2-lic-m-deactivate");
    if (deactivateBtn) {
      deactivateBtn.addEventListener("click", async function () {
        try {
          const res = await fetch("/api/license/deactivate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({})
          });
          const data = await res.json();
          const updated = extractStatusPayload(data);
          if (updated) setStatus(updated);
          if (status.protectedMode) {
            window.location.reload();
          } else {
            renderLicenseModalBody(body);
          }
        } catch (err) {
          const msgEl = body.querySelector("#jma2-lic-m-msg");
          if (msgEl) {
            msgEl.innerHTML = `<span style="color:var(--danger,#dc2626);">⚠️ 解除に失敗しました: ${escapeHtml(String(err))}</span>`;
          }
        }
      });
    }

    const allCb = body.querySelector("#jma2-iss-mod-all");
    const modCbs = Array.from(body.querySelectorAll(".jma2-iss-mod-cb"));
    if (allCb) {
      allCb.addEventListener("change", function () {
        const isAll = allCb.checked;
        modCbs.forEach(function (cb) {
          cb.disabled = isAll;
          if (isAll) cb.checked = false;
        });
      });
    }

    const genBtn = body.querySelector("#jma2-iss-generate");
    if (genBtn) {
      genBtn.addEventListener("click", async function () {
        const errEl = body.querySelector("#jma2-iss-err");
        if (errEl) errEl.textContent = "";

        let modules = ["all"];
        if (allCb && !allCb.checked) {
          const picked = modCbs.filter(function (cb) { return cb.checked; }).map(function (cb) { return cb.value; });
          modules = picked.length > 0 ? picked : ["all"];
        }

        const trialVal = (body.querySelector("#jma2-iss-trial")?.value || "").trim();
        const launchVal = (body.querySelector("#jma2-iss-launches")?.value || "").trim();
        const expVal = (body.querySelector("#jma2-iss-expires")?.value || "").trim();
        const machineVal = (body.querySelector("#jma2-iss-machine")?.value || "").trim();

        const payload = {
          licensee: (body.querySelector("#jma2-iss-name")?.value || "").trim() || "Licensed User",
          plan: body.querySelector("#jma2-iss-plan")?.value || "school",
          expires_at: expVal || null,
          trial_days: trialVal ? parseInt(trialVal, 10) : null,
          machine_id: machineVal || null,
          bind_first_pc: Boolean(body.querySelector("#jma2-iss-bind")?.checked),
          max_launches: launchVal ? parseInt(launchVal, 10) : null,
          modules: modules,
          watermark: Boolean(body.querySelector("#jma2-iss-wm")?.checked),
          note: (body.querySelector("#jma2-iss-note")?.value || "").trim()
        };

        genBtn.disabled = true;
        try {
          const res = await fetch("/api/license/issue", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          if (!res.ok || data.ok === false || !data.key) {
            if (errEl) errEl.textContent = "⚠️ " + (data.error || "キーの発行に失敗しました。");
            return;
          }
          const wrap = body.querySelector("#jma2-iss-output-wrap");
          const out = body.querySelector("#jma2-iss-output");
          if (wrap && out) {
            wrap.style.display = "block";
            out.value = data.key;
          }
        } catch (err) {
          if (errEl) errEl.textContent = "⚠️ 通信エラー: " + String(err);
        } finally {
          genBtn.disabled = false;
        }
      });
    }

    const copyKeyBtn = body.querySelector("#jma2-iss-copy");
    if (copyKeyBtn) {
      copyKeyBtn.addEventListener("click", function () {
        const v = body.querySelector("#jma2-iss-output")?.value || "";
        if (navigator.clipboard) {
          navigator.clipboard.writeText(v).catch(function () {});
        }
        copyKeyBtn.textContent = "✅ コピーしました";
        setTimeout(function () { copyKeyBtn.textContent = "📋 キーをコピー"; }, 1500);
      });
    }

    const testApplyBtn = body.querySelector("#jma2-iss-test-apply");
    if (testApplyBtn) {
      testApplyBtn.addEventListener("click", function () {
        const v = body.querySelector("#jma2-iss-output")?.value || "";
        const inp = body.querySelector("#jma2-lic-m-key-input");
        if (inp) inp.value = v;
        body.querySelector("#jma2-lic-m-activate")?.click();
      });
    }
  }

  return {
    init: init,
    setStatus: setStatus,
    getStatus: getStatus,
    isModuleAllowed: isModuleAllowed,
    renderLockGate: renderLockGate,
    openModal: openModal,
    closeModal: closeModal,
    applyProtectionLayers: applyProtectionLayers,
    openLicenseModal: openModal,
    updateHeaderLicensePill: updateHeaderLicensePill
  };
})();
