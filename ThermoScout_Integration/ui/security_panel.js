(function () {
  async function initSecurityUI() {
    let me;
    try {
      const res = await fetch("/api/me", { cache: "no-store" });
      if (res.status === 401) {
        window.location.href = "/login";
        return;
      }
      me = await res.json();
    } catch {
      return;
    }

    const header = document.querySelector(".header");
    if (!header) return;

    const bar = document.createElement("div");
    bar.style.display = "flex";
    bar.style.alignItems = "center";
    bar.style.gap = "10px";
    bar.style.flexWrap = "wrap";

    const roleColor = me.role === "admin" ? "#00838f" : "#6a4c93";
    const tlsLabel = me.https ? "TLS/HTTPS" : "Local HTTP";
    const tlsColor = me.https ? "#1b5e20" : "#424242";

    bar.innerHTML = `
      <span style="background:${tlsColor};color:#fff;padding:4px 10px;border-radius:12px;font-size:0.78rem;">
        ${tlsLabel}
      </span>
      <span style="background:${roleColor};color:#fff;padding:4px 10px;border-radius:12px;font-size:0.78rem;">
        ${me.username} (${me.role.toUpperCase()})
      </span>
      <button id="btn-sec-logs" style="background:#1e1e1e;color:#00bcd4;border:1px solid #00bcd4;padding:5px 11px;border-radius:6px;cursor:pointer;font-size:0.8rem;">
        Encrypted Logs
      </button>
      <button id="btn-logout" style="background:#2c1616;color:#ef9a9a;border:1px solid #c62828;padding:5px 11px;border-radius:6px;cursor:pointer;font-size:0.8rem;">
        Logout
      </button>
    `;

    const statusBadge = document.getElementById("connection-status");
    if (statusBadge) {
      bar.appendChild(statusBadge);
    }
    header.appendChild(bar);

    document.getElementById("btn-logout").addEventListener("click", async () => {
      await fetch("/api/logout", { method: "POST" });
      window.location.href = "/login";
    });

    document.getElementById("btn-sec-logs").addEventListener("click", openSecurityModal);
  }

  function createModalShell() {
    let overlay = document.getElementById("sec-modal-overlay");
    if (overlay) overlay.remove();

    overlay = document.createElement("div");
    overlay.id = "sec-modal-overlay";
    overlay.style.cssText =
      "position:fixed;inset:0;background:rgba(0,0,0,0.78);display:flex;align-items:center;justify-content:center;z-index:9999;padding:20px;";

    overlay.innerHTML = `
      <div style="background:#1e1e1e;border:1px solid #444;border-radius:10px;width:100%;max-width:860px;max-height:82vh;display:flex;flex-direction:column;overflow:hidden;">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:14px 18px;border-bottom:1px solid #333;">
          <h2 style="color:#00bcd4;font-size:1.05rem;margin:0;">Security Vault — AES-Encrypted Logs & Audit Trail</h2>
          <div style="display:flex;gap:8px;">
            <a id="sec-export-csv" href="/api/security/export.csv" style="display:none;background:#00bcd4;color:#000;text-decoration:none;padding:5px 11px;border-radius:6px;font-size:0.8rem;font-weight:700;">Export CSV</a>
            <button id="sec-modal-close" style="background:#333;color:#fff;border:none;padding:5px 11px;border-radius:6px;cursor:pointer;">Close</button>
          </div>
        </div>
        <div id="sec-modal-body" style="padding:16px 18px;overflow-y:auto;font-size:0.86rem;line-height:1.5;color:#e0e0e0;">
          Loading encrypted logs...
        </div>
      </div>
    `;

    document.body.appendChild(overlay);
    document.getElementById("sec-modal-close").onclick = () => overlay.remove();
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) overlay.remove();
    });
    return overlay;
  }

  async function openSecurityModal() {
    createModalShell();
    const body = document.getElementById("sec-modal-body");
    const exportBtn = document.getElementById("sec-export-csv");

    try {
      const res = await fetch("/api/security/logs", { cache: "no-store" });
      const data = await res.json();

      if (res.status === 403) {
        body.innerHTML = `
          <div style="background:#3b1212;border:1px solid #c62828;padding:14px;border-radius:8px;color:#ff8a80;">
            <strong>403 Forbidden (RBAC Enforced):</strong> ${data.error}<br><br>
            Sign in with the <strong>admin</strong> account to decrypt anomaly records, inspect audit logs, or export CSV reports.
          </div>
        `;
        return;
      }

      if (!res.ok) {
        body.textContent = data.error || "Failed to load logs.";
        return;
      }

      exportBtn.style.display = "inline-block";

      const anomalyRows = (data.anomalies || [])
        .slice(0, 15)
        .map(
          (a) => `
          <tr style="border-bottom:1px solid #2f2f2f;">
            <td style="padding:6px;">${a.timestamp || ""}</td>
            <td style="padding:6px;">#${a.frame_id ?? ""}</td>
            <td style="padding:6px;color:#ff9800;">${a.max_temp_c ?? ""} °C</td>
            <td style="padding:6px;">+${a.max_local_diff_c ?? ""} °C</td>
            <td style="padding:6px;">${a.latitude != null ? `${Number(a.latitude).toFixed(5)}, ${Number(a.longitude).toFixed(5)}` : "N/A"}</td>
          </tr>`
        )
        .join("");

      const rawCipher = (data.raw_ciphertext_sample || [])
        .map((ln) => `<div style="word-break:break-all;margin-bottom:6px;color:#80cbc4;">${ln}</div>`)
        .join("");

      const auditRows = (data.audit_events || [])
        .slice(0, 15)
        .map(
          (ev) => `
          <div style="padding:5px 0;border-bottom:1px solid #2b2b2b;">
            <span style="color:#9e9e9e;">[${ev.timestamp}]</span>
            <strong style="color:${ev.outcome === "success" ? "#4caf50" : "#ef5350"};">${ev.event}</strong>
            — user: <code>${ev.username}</code> (role: ${ev.role || "n/a"}, ip: ${ev.ip})
          </div>`
        )
        .join("");

      body.innerHTML = `
        <h3 style="color:#00bcd4;margin-bottom:8px;">1. Decrypted Anomaly Records (${data.anomalies.length})</h3>
        <div style="overflow-x:auto;margin-bottom:18px;">
          <table style="width:100%;border-collapse:collapse;text-align:left;font-size:0.82rem;">
            <thead>
              <tr style="border-bottom:1px solid #444;color:#9e9e9e;">
                <th style="padding:6px;">Time (UTC)</th>
                <th style="padding:6px;">Frame</th>
                <th style="padding:6px;">Peak Temp</th>
                <th style="padding:6px;">Local ΔT</th>
                <th style="padding:6px;">Drone GPS</th>
              </tr>
            </thead>
            <tbody>${anomalyRows || '<tr><td colspan="5" style="padding:8px;color:#999;">No anomalies logged yet.</td></tr>'}</tbody>
          </table>
        </div>

        <h3 style="color:#00bcd4;margin-bottom:8px;">2. Encryption-at-Rest Proof (Raw Ciphertext from logs/anomalies.enc)</h3>
        <div style="background:#111;border:1px solid #333;border-radius:6px;padding:10px;font-family:monospace;font-size:0.74rem;margin-bottom:18px;">
          ${rawCipher || '<span style="color:#777;">Waiting for first encrypted anomaly write...</span>'}
        </div>

        <h3 style="color:#00bcd4;margin-bottom:8px;">3. Encrypted Security Audit Trail (${data.audit_events.length})</h3>
        <div style="background:#151515;border:1px solid #333;border-radius:6px;padding:10px;font-size:0.8rem;">
          ${auditRows || "No audit events recorded."}
        </div>
      `;
    } catch (err) {
      body.textContent = "Error fetching security logs.";
    }
  }

  initSecurityUI();
})();