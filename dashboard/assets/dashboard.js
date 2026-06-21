(() => {
  "use strict";

  const FILES = {
    candidates: "../data/input/candidate-repositories.csv",
    metadata: "../data/intermediate/repository-validation-results.csv",
    tests: "../data/processed/repository-test-validation-results.csv",
  };
  const REFRESH_INTERVAL = 30000;
  const number = new Intl.NumberFormat("en-US");
  let repositoryRows = [];

  function parseCSV(text) {
    const delimiter = detectDelimiter(text);
    const rows = [];
    let row = [];
    let field = "";
    let quoted = false;

    for (let index = 0; index < text.length; index += 1) {
      const character = text[index];
      if (quoted) {
        if (character === '"' && text[index + 1] === '"') {
          field += '"';
          index += 1;
        } else if (character === '"') {
          quoted = false;
        } else {
          field += character;
        }
      } else if (character === '"') {
        quoted = true;
      } else if (character === delimiter) {
        row.push(field);
        field = "";
      } else if (character === "\n") {
        row.push(field.replace(/\r$/, ""));
        rows.push(row);
        row = [];
        field = "";
      } else {
        field += character;
      }
    }
    if (field || row.length) {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
    }
    const headers = rows.shift() || [];
    return rows.filter((values) => values.some(Boolean)).map((values) =>
      Object.fromEntries(headers.map((header, index) => [header.replace(/^\uFEFF/, ""), values[index] || ""]))
    );
  }

  function detectDelimiter(text) {
    const line = text.split(/\r?\n/, 1)[0];
    let commas = 0;
    let semicolons = 0;
    let quoted = false;
    for (const character of line) {
      if (character === '"') quoted = !quoted;
      if (!quoted && character === ",") commas += 1;
      if (!quoted && character === ";") semicolons += 1;
    }
    return semicolons > commas ? ";" : ",";
  }

  async function loadLiveData() {
    const entries = await Promise.all(Object.entries(FILES).map(async ([key, path]) => {
      const response = await fetch(`${path}?t=${Date.now()}`, { cache: "no-store" });
      if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
      return [key, parseCSV(await response.text())];
    }));
    return Object.fromEntries(entries);
  }

  function getStatus(row) {
    if (row.error || row.test_collection_error) return "error";
    if (row.tests_approved === "approved") return "approved";
    if (row.tests_approved === "rejected") return "rejected";
    return "pending";
  }

  function testCollected(row) {
    return !row.test_collection_error && ["approved", "rejected"].includes(row.tests_approved);
  }

  function group(rows, key) {
    return rows.reduce((groups, row) => {
      const name = row[key] || "Not detected";
      groups[name] = groups[name] || [];
      groups[name].push(row);
      return groups;
    }, {});
  }

  function setText(selector, value) {
    const element = document.querySelector(selector);
    if (element) element.textContent = value;
  }

  function percent(value, total) {
    return total ? Math.round((value / total) * 100) : 0;
  }

  function median(values) {
    const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
    if (!sorted.length) return 0;
    const middle = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
  }

  function uniqueByUrl(rows) {
    const unique = new Map();
    rows.forEach((row) => {
      const key = (row.url || row.github_name_with_owner || row.name || "").toLowerCase();
      if (!unique.has(key)) {
        unique.set(key, { ...row });
        return;
      }
      const existing = unique.get(key);
      ["stars", "commit_count_main", "test_case_count", "test_files_count"].forEach((field) => {
        if ((Number(row[field]) || 0) > (Number(existing[field]) || 0)) existing[field] = row[field];
      });
      if ((row.last_commit_at || "") > (existing.last_commit_at || "")) existing.last_commit_at = row.last_commit_at;
      const rowActivity = row.last_commit_months_ago === "" || row.last_commit_months_ago == null ? Infinity : Number(row.last_commit_months_ago);
      const existingActivity = existing.last_commit_months_ago === "" || existing.last_commit_months_ago == null ? Infinity : Number(existing.last_commit_months_ago);
      if (rowActivity < existingActivity) {
        existing.last_commit_months_ago = row.last_commit_months_ago;
      }
    });
    return [...unique.values()];
  }

  function render(data, mode) {
    const candidates = data.candidates || [];
    const metadata = data.metadata || [];
    const tests = data.tests || [];
    repositoryRows = mergeRows(candidates, metadata, tests);
    const uniqueRepositories = uniqueByUrl(repositoryRows);
    const metadataSuccess = metadata.filter((row) => row.github_name_with_owner && !row.error).length;
    const collected = tests.filter(testCollected).length;
    const approved = tests.filter((row) => row.tests_approved === "approved" && !row.test_collection_error).length;
    const rejected = tests.filter((row) => row.tests_approved === "rejected" && !row.test_collection_error).length;
    const errors = repositoryRows.filter((row) => row.status === "error").length;
    const pending = Math.max(candidates.length - collected - errors, 0);
    const completedTests = tests.filter(testCollected);
    const totalCases = completedTests.reduce((sum, row) => sum + (Number(row.test_case_count) || 0), 0);
    const totalFiles = completedTests.reduce((sum, row) => sum + (Number(row.test_files_count) || 0), 0);

    setText('[data-metric="candidates"]', number.format(uniqueRepositories.length));
    setText('[data-detail="candidates"]', `${candidates.length} dataset entries; ${candidates.length - uniqueRepositories.length} repeated across sources`);
    setText('[data-metric="metadata-success"]', number.format(metadataSuccess));
    setText('[data-metric="tests-collected"]', number.format(collected));
    setText('[data-metric="approved"]', number.format(approved));
    setText('[data-metric="pending"]', number.format(pending));
    setText('[data-metric="errors"]', number.format(errors));
    setText('[data-metric="approval-rate"]', `${percent(approved, collected)}%`);
    setText('[data-metric="test-cases"]', number.format(totalCases));
    setText('[data-metric="test-files"]', number.format(totalFiles));
    setText('[data-detail="metadata"]', `${percent(metadataSuccess, candidates.length)}% of dataset entries`);
    setText('[data-detail="tests"]', `${percent(collected, candidates.length)}% of dataset entries`);
    setText('[data-detail="approved"]', `${rejected} rejected after inspection`);
    setText('[data-detail="outcome-total"]', `${collected} completed`);
    document.querySelector('[data-progress="metadata"]').style.width = `${percent(metadataSuccess, candidates.length)}%`;
    document.querySelector('[data-progress="tests"]').style.width = `${percent(collected, candidates.length)}%`;

    const candidateLanguages = group(candidates, "language");
    const languageCounts = Object.values(candidateLanguages).map((rows) => rows.length);
    const balanceDifference = languageCounts.length ? Math.max(...languageCounts) - Math.min(...languageCounts) : 0;
    setText('[data-metric="language-balance"]', balanceDifference === 0 ? "Even" : `${balanceDifference} entry gap`);
    setText('[data-metric="next-batch"]', pending ? `#${Math.floor(collected / 5) + 1}` : "Complete");

    setText('[data-metric="dataset-entries"]', number.format(candidates.length));
    setText('[data-metric="duplicate-entries"]', number.format(candidates.length - uniqueRepositories.length));
    setText('[data-metric="stars"]', number.format(uniqueRepositories.reduce((sum, row) => sum + (Number(row.stars) || 0), 0)));
    setText('[data-metric="commits"]', number.format(uniqueRepositories.reduce((sum, row) => sum + (Number(row.commit_count_main) || 0), 0)));
    setText('[data-metric="median-age"]', `${median(uniqueRepositories.map((row) => Number(row.age_years))).toFixed(1)} yr`);
    setText('[data-metric="median-activity"]', `${median(uniqueRepositories.map((row) => Number(row.last_commit_months_ago))).toFixed(2)} mo`);

    renderLanguageChart(candidates, tests);
    renderSourceChart(candidates, tests);
    renderFrameworkChart(tests);
    renderReasonChart(tests);
    renderOutcomes(approved, rejected, pending, errors);
    renderRankings(uniqueRepositories);
    renderRepositoryTable();
    renderRoadmap();

    setText("[data-data-mode]", mode === "live" ? "Live CSV data" : "Bundled snapshot");
    setText("[data-last-updated]", `Updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`);
  }

  function renderLanguageChart(candidates, tests) {
    const candidateGroups = group(candidates, "language");
    const inspectedGroups = group(tests.filter(testCollected), "language");
    const approvedGroups = group(
      tests.filter((row) => row.tests_approved === "approved" && !row.test_collection_error),
      "language"
    );
    const values = Object.entries(candidateGroups).map(([label, rows]) => {
      const inspectedCount = (inspectedGroups[label] || []).length;
      const approvedCount = (approvedGroups[label] || []).length;
      const approvalRate = percent(approvedCount, inspectedCount);
      return {
        label,
        value: approvedCount,
        total: inspectedCount,
        percentage: approvalRate,
        text: `${approvedCount} / ${inspectedCount} (${approvalRate}%)`,
      };
    });
    renderBars("language", values);
  }

  function renderSourceChart(candidates, tests) {
    const candidateGroups = group(candidates, "source");
    const collectedGroups = group(tests.filter(testCollected), "source");
    const approvedGroups = group(
      tests.filter((row) => row.tests_approved === "approved" && !row.test_collection_error),
      "source"
    );
    const values = Object.keys(candidateGroups).map((label) => {
      const collectedCount = (collectedGroups[label] || []).length;
      const approvedCount = (approvedGroups[label] || []).length;
      const approvalRate = percent(approvedCount, collectedCount);
      return {
        label,
        value: approvedCount,
        total: collectedCount,
        percentage: approvalRate,
        text: `${approvedCount} / ${collectedCount} (${approvalRate}%)`,
      };
    });
    renderBars("source", values);
  }

  function renderFrameworkChart(tests) {
    const counts = {};
    tests.filter(testCollected).forEach((row) => {
      const frameworks = (row.test_framework_detected || "Not detected").split(",").map((item) => item.trim());
      frameworks.forEach((framework) => { counts[framework] = (counts[framework] || 0) + 1; });
    });
    const values = Object.entries(counts).map(([label, value]) => ({ label, value, text: number.format(value) })).sort((a, b) => b.value - a.value);
    renderBars("framework", values, Math.max(...values.map((item) => item.value), 1));
  }

  function renderReasonChart(tests) {
    const counts = {};
    tests.forEach((row) => {
      let reason = "Pending inspection";
      if (row.test_collection_error) reason = "Collection error";
      else if (row.tests_approved === "approved") reason = "Approved: test criteria met";
      else if (row.tests_approved === "rejected") reason = row.test_validation_reasons || "Rejected: criteria not met";
      counts[reason] = (counts[reason] || 0) + 1;
    });
    const values = Object.entries(counts)
      .map(([label, value]) => ({ label, value, text: number.format(value) }))
      .sort((a, b) => b.value - a.value);
    renderBars("reason", values);
  }

  function renderBars(chart, values, maximum = Math.max(...values.map((item) => item.value), 1)) {
    const element = document.querySelector(`[data-chart="${chart}"]`);
    element.innerHTML = values.map((item) => `
      <div class="bar-row">
        <span class="bar-label" title="${escapeHTML(item.label)}">${escapeHTML(item.label)}</span>
        <span class="bar-track" title="${item.percentage ?? percent(item.value, maximum)}%"><i style="width:${item.percentage ?? percent(item.value, maximum)}%"></i></span>
        <strong class="bar-value">${escapeHTML(item.text)}</strong>
      </div>`).join("") || '<span class="muted">No data collected yet.</span>';
  }

  function renderOutcomes(approved, rejected, pending, errors) {
    const total = approved + rejected + pending + errors;
    const approvedEnd = percent(approved, total);
    const rejectedEnd = approvedEnd + percent(rejected, total);
    const pendingEnd = rejectedEnd + percent(pending, total);
    document.querySelector("[data-donut]").style.background = `conic-gradient(var(--accent-strong) 0 ${approvedEnd}%, var(--red) ${approvedEnd}% ${rejectedEnd}%, var(--amber) ${rejectedEnd}% ${pendingEnd}%, var(--purple) ${pendingEnd}% 100%)`;
    const items = [
      ["Approved", approved, "var(--accent-strong)"],
      ["Rejected", rejected, "var(--red)"],
      ["Pending", pending, "var(--amber)"],
      ["Error", errors, "var(--purple)"],
    ];
    document.querySelector("[data-outcome-legend]").innerHTML = items.map(([label, value, color]) => `<div class="legend-row"><i style="background:${color}"></i><span>${label}</span><strong>${value}</strong></div>`).join("");
  }

  function mergeRows(candidates, metadata, tests) {
    const rowCount = Math.max(candidates.length, metadata.length, tests.length);
    const urlCounts = {};
    candidates.forEach((row) => {
      const key = (row.url || "").toLowerCase();
      urlCounts[key] = (urlCounts[key] || 0) + 1;
    });
    const priority = { error: 0, pending: 1, rejected: 2, approved: 3 };
    return Array.from({ length: rowCount }, (_, index) => {
      const row = { ...(candidates[index] || {}), ...(metadata[index] || {}), ...(tests[index] || {}) };
      return { ...row, status: getStatus(row), duplicateEntries: urlCounts[(row.url || "").toLowerCase()] || 1 };
    }).sort((a, b) => priority[a.status] - priority[b.status] || a.name.localeCompare(b.name));
  }

  function renderRankings(rows) {
    const rankings = [
      ["tests", "test_case_count"],
      ["stars", "stars"],
      ["commits", "commit_count_main"],
    ];
    rankings.forEach(([name, field]) => {
      const topRows = [...rows].sort((a, b) => (Number(b[field]) || 0) - (Number(a[field]) || 0)).slice(0, 5);
      document.querySelector(`[data-ranking="${name}"]`).innerHTML = topRows.map((row) => `
        <li><a href="${escapeHTML(row.url || "#")}" target="_blank" rel="noreferrer">${escapeHTML(row.name || row.github_name_with_owner || "Unknown")}</a><strong>${number.format(Number(row[field]) || 0)}</strong></li>
      `).join("");
    });
  }

  function renderRepositoryTable() {
    const query = document.querySelector("[data-search]").value.trim().toLowerCase();
    const status = document.querySelector("[data-status-filter]").value;
    const language = document.querySelector("[data-language-filter]").value;
    const source = document.querySelector("[data-source-filter]").value;
    const rows = repositoryRows.filter((row) => {
      const searchable = `${row.name} ${row.github_name_with_owner} ${row.language} ${row.source}`.toLowerCase();
      return (!query || searchable.includes(query))
        && (status === "all" || row.status === status)
        && (language === "all" || row.language === language)
        && (source === "all" || row.source === source);
    });
    setText("[data-visible-count]", `${rows.length} ${rows.length === 1 ? "entry" : "entries"}`);
    document.querySelector("[data-repository-rows]").innerHTML = rows.map((row) => `
      <tr>
        <td><span class="repository-name"><a href="${escapeHTML(row.url || "#")}" target="_blank" rel="noreferrer">${escapeHTML(row.name || "Unknown")}</a><small>${escapeHTML(row.github_name_with_owner || "Metadata pending")} · ${escapeHTML(row.default_branch || "branch pending")}${row.duplicateEntries > 1 ? ` · ${row.duplicateEntries} source entries` : ""}</small></span></td>
        <td>${escapeHTML(row.language || "--")}</td>
        <td>${escapeHTML(row.source || "--")}</td>
        <td>${row.age_years !== "" && row.age_years != null ? `${Number(row.age_years).toFixed(1)} yr` : "--"}</td>
        <td><span class="repository-name"><span>${row.last_commit_at ? escapeHTML(row.last_commit_at.slice(0, 10)) : "--"}</span><small>${row.last_commit_months_ago !== "" && row.last_commit_months_ago != null ? `${Number(row.last_commit_months_ago).toFixed(2)} months ago` : ""}</small></span></td>
        <td>${row.stars !== "" && row.stars != null ? number.format(Number(row.stars)) : "--"}</td>
        <td>${row.commit_count_main !== "" && row.commit_count_main != null ? number.format(Number(row.commit_count_main)) : "--"}</td>
        <td>${escapeHTML(row.test_framework_detected || "--")}</td>
        <td>${row.test_case_count !== "" && row.test_case_count != null ? number.format(Number(row.test_case_count)) : "--"}</td>
        <td>${row.test_files_count !== "" && row.test_files_count != null ? number.format(Number(row.test_files_count)) : "--"}</td>
        <td><span class="status-reason"><span><span class="status-pill status-${row.status}">${row.status}</span></span><small>${escapeHTML(row.test_collection_error || row.error || row.test_validation_reasons || row.validation_reasons || (row.status === "approved" ? "Test-suite criteria met" : "Waiting for collection"))}</small></span></td>
      </tr>`).join("") || '<tr><td colspan="11">No entries match these filters.</td></tr>';
  }

  function renderRoadmap() {
    const phases = [
      ["Initial Study", "April", 3, "Literature review"],
      ["Criteria Definition", "May", 4, "Repository selection"],
      ["Tool Study", "June", 5, "Setup and integration"],
      ["Data Collection", "July", 6, "Batch extraction"],
      ["Window Definition", "September", 8, "3/6/9/12 months"],
      ["Dynamic Calculation", "November", 10, "ARIMA / SARIMA / Prophet"],
      ["Thesis Writing", "November", 10, "Comparative analysis"],
    ];
    const month = new Date().getMonth();
    document.querySelector("[data-roadmap]").innerHTML = phases.map(([name, deadline, phaseMonth, detail]) => {
      const state = month > phaseMonth ? "complete" : month === phaseMonth ? "current" : "upcoming";
      return `<article class="roadmap-step ${state}"><strong>${name}</strong><span>${deadline}</span><small>${detail}</small></article>`;
    }).join("");
  }

  function escapeHTML(value) {
    return String(value).replace(/[&<>'"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" }[character]));
  }

  async function refresh() {
    const button = document.querySelector("[data-refresh]");
    const alert = document.querySelector("[data-alert]");
    button.disabled = true;
    try {
      render(await loadLiveData(), "live");
      alert.hidden = true;
    } catch (error) {
      if (window.DASHBOARD_SNAPSHOT) {
        render(window.DASHBOARD_SNAPSHOT, "snapshot");
        alert.textContent = "Live CSV files are unavailable. Showing the bundled snapshot; serve the repository root over HTTP for automatic updates.";
        alert.hidden = false;
      } else {
        alert.textContent = `Dashboard data could not be loaded: ${error.message}`;
        alert.hidden = false;
      }
    } finally {
      button.disabled = false;
    }
  }

  const root = document.documentElement;
  const toggle = document.querySelector("[data-theme-toggle]");
  function syncToggleLabel() {
    toggle.textContent = root.classList.contains("light") ? "Switch to dark mode" : "Switch to light mode";
  }
  toggle.addEventListener("click", () => {
    root.classList.toggle("light");
    localStorage.setItem("docs-theme", root.classList.contains("light") ? "light" : "dark");
    syncToggleLabel();
  });
  document.querySelector("[data-refresh]").addEventListener("click", refresh);
  document.querySelector("[data-search]").addEventListener("input", renderRepositoryTable);
  document.querySelector("[data-status-filter]").addEventListener("change", renderRepositoryTable);
  document.querySelector("[data-language-filter]").addEventListener("change", renderRepositoryTable);
  document.querySelector("[data-source-filter]").addEventListener("change", renderRepositoryTable);
  syncToggleLabel();
  refresh();
  window.setInterval(refresh, REFRESH_INTERVAL);
})();
