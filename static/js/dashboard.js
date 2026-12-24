
const API_URL = "/api/systems";
const HISTORY_API_URL = "/api/history/";
const REFRESH_INTERVAL = 5000;
const HISTORY_REFRESH_INTERVAL = 30000;
const HISTORY_DISPLAY_LIMIT = 40;
const ML_WORKFLOW_API_URL = "/api/ml-workflow/";
const ML_WORKFLOW_REFRESH_INTERVAL = 30000;
const ML_WORKFLOW_DISPLAY_LIMIT = 10;

let selectedDeviceId = null;
let currentSystems = [];
let historyRecords = [];
let lastHistoryFetch = 0;
let historyRequestInProgress = false;
let selectedServiceKey = null;
let mlWorkflowRecords = [];
let lastMLWorkflowFetch = 0;
let mlWorkflowRequestInProgress = false;
let mlWorkflowRequestSequence = 0;

// Safely display text received from the backend.
function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

// Format percentages.
function formatPercent(value) {
    return `${Number(value).toFixed(1)}%`;
}

// Format timestamps.
function formatTime(timestamp) {
    if (!timestamp) return "Unknown";

    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) return "Unknown";

    return date.toLocaleString();
}

// Get overall device status.
function getSystemStatus(system) {
    const deviceSeverity = system.device_diagnosis?.severity;

    const services = Object.values(system.services || {});

    const allServicesHealthy = services.every(service =>
        service.diagnosis?.severity === "none"
    );

    if (
        deviceSeverity === "critical" ||
        services.some(service => service.diagnosis?.severity === "critical")
    ) {
        return "Critical";
    }

    if (deviceSeverity === "high" || !allServicesHealthy) {
        return "Attention Required";
    }

    if (deviceSeverity === "medium") {
        return "Warning";
    }

    return "Healthy";
}

// Update the overview cards.
function updateOverview(systems) {
    const totalSystems = systems.length;

    const healthySystems = systems.filter(system =>
        getSystemStatus(system) === "Healthy"
    ).length;

    let activeFaults = 0;
    let totalServices = 0;

    systems.forEach(system => {
        const faultTypes = system.device_diagnosis?.fault_type || [];

        activeFaults += faultTypes.filter(fault =>
            fault !== "normal"
        ).length;

        const services = Object.values(system.services || {});

        totalServices += services.length;

        services.forEach(service => {
            const findings = service.diagnosis?.findings || [];

            activeFaults += findings.filter(finding =>
                finding !== "healthy"
            ).length;
        });
    });

    document.getElementById("totalSystems").textContent = totalSystems;
    document.getElementById("healthySystems").textContent = healthySystems;
    document.getElementById("activeFaults").textContent = activeFaults;
    document.getElementById("totalServices").textContent = totalServices;
}

// Display connected devices.
function updateSystemsTable(systems) {
    const tableBody = document.getElementById("systemsTableBody");

    if (systems.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="5" class="empty-state">
                    No registered systems found.
                </td>
            </tr>
        `;
        return;
    }

    tableBody.innerHTML = systems.map(system => {
        const status = getSystemStatus(system);

        const statusClass = status === "Healthy"
            ? "healthy"
            : status === "Critical"
                ? "critical"
                : "warning";

        return `
            <tr>
                <td>
                    <strong>${escapeHTML(system.hostname)}</strong>
                    <br>
                    <small>${escapeHTML(system.device_id)}</small>
                </td>

                <td>${formatPercent(system.cpu_usage_percent)}</td>

                <td>${formatPercent(system.memory_percent)}</td>

                <td>
                    <span class="health-badge ${statusClass}">
                        ${escapeHTML(status)}
                    </span>
                </td>

                <td>${escapeHTML(formatTime(system.server_received_at))}</td>
            </tr>
        `;
    }).join("");
}


// Display service monitoring cards and recovery information.
function updateServices(systems) {
    const container = document.getElementById("servicesContainer");

    const serviceCards = [];

    systems.forEach(system => {
        const services = system.services || {};

        Object.values(services).forEach(service => {
            const diagnosis = service.diagnosis || {};
            const plan = diagnosis.recovery_plan || {};
            const execution = diagnosis.execution_result || {};

            const severity = diagnosis.severity || "unknown";

            const statusClass = severity === "none"
                ? "healthy"
                : severity === "critical"
                    ? "critical"
                    : "warning";

            const responseTime = service.response_time_ms == null
                ? "Unavailable"
                : `${Number(service.response_time_ms).toFixed(1)} ms`;

            const actions = Array.isArray(plan.proposed_actions)
                ? plan.proposed_actions
                : [];

            const recoveryActions = actions.length
                ? `<ul>${actions.map(action =>
                    `<li>${escapeHTML(action)}</li>`
                ).join("")}</ul>`
                : "<p>No recovery actions proposed.</p>";

            serviceCards.push(`
                <div class="service-card">
                    <div class="service-card-top">
                        <h3>${escapeHTML(service.service)}</h3>

                        <span class="health-badge ${statusClass}">
                            ${escapeHTML(diagnosis.health_status || service.status)}
                        </span>
                    </div>

                    <p>Device: ${escapeHTML(system.hostname)}</p>

                    <p>Response Time: ${escapeHTML(responseTime)}</p>

                    <p>HTTP Status: ${escapeHTML(service.http_status ?? "N/A")}</p>

                    <p>Severity: ${escapeHTML(severity.toUpperCase())}</p>

                    <hr>

                    <h4>Recovery Planning</h4>

                    <p>Recovery Mode:
                        <strong>${escapeHTML(plan.recovery_mode || "Not available")}</strong>
                    </p>

                    <p>Human Approval Required:
                        <strong>${plan.requires_human_approval ? "Yes" : "No"}</strong>
                    </p>

                    <p>${escapeHTML(plan.planning_reason || "No planning details available.")}</p>

                    <h4>Proposed Recovery Actions</h4>

                    ${recoveryActions}

                    <hr>

                    <h4>Execution Result</h4>

                    <p>Status:
                        <strong>${escapeHTML(execution.status || "Not available")}</strong>
                    </p>

                    <p>${escapeHTML(execution.message || "No execution details available.")}</p>

                    <p>Verification:
                        ${escapeHTML(execution.verification?.message || "Not available")}
                    </p>

                    <p>Simulation:
                        <strong>${execution.verification?.simulated === true ? "Yes" : "Not confirmed"}</strong>
                    </p>
                </div>
            `);
        });
    });

    container.innerHTML = serviceCards.length
        ? serviceCards.join("")
        : `<div class="service-card">No service observations available.</div>`;
}


// Display detected faults and alerts.
function updateAlerts(systems) {
    const container = document.getElementById("alertsContainer");

    const alerts = [];

    systems.forEach(system => {
        const diagnosis = system.device_diagnosis || {};

        const faults = diagnosis.fault_type || [];

        faults.filter(fault => fault !== "normal").forEach(fault => {
            alerts.push({
                device: system.hostname,
                fault: fault.replaceAll("_", " "),
                severity: diagnosis.severity || "unknown",
                explanation: diagnosis.explanation || "Device fault detected."
            });
        });

        Object.values(system.services || {}).forEach(service => {
            const serviceDiagnosis = service.diagnosis || {};

            (serviceDiagnosis.alerts || []).forEach(alert => {
                alerts.push({
                    device: system.hostname,
                    fault: service.service,
                    severity: serviceDiagnosis.severity || "unknown",
                    explanation: alert
                });
            });
        });
    });

    if (alerts.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                No active faults detected.
            </div>
        `;
        return;
    }

    container.innerHTML = alerts.map(alert => {
        const severityClass = alert.severity === "critical"
            ? "critical"
            : alert.severity === "high"
                ? "warning"
                : "info";

        return `
            <div class="alert-item">
                <div class="alert-indicator ${severityClass}"></div>

                <div class="alert-content">
                    <strong>${escapeHTML(alert.fault)}</strong>
                    <p>${escapeHTML(alert.explanation)}</p>
                    <small>Device: ${escapeHTML(alert.device)}</small>
                </div>

                <span class="health-badge ${severityClass}">
                    ${escapeHTML(alert.severity.toUpperCase())}
                </span>
            </div>
        `;
    }).join("");
}

// Set up the historical analytics device selector.
function updateHistorySelector(systems) {
    const cpuContainer = document.getElementById("cpuChart");
    const memoryContainer = document.getElementById("memoryChart");

    if (systems.length === 0) {
        selectedDeviceId = null;
        historyRecords = [];

        cpuContainer.innerHTML = "<p>No registered devices available.</p>";
        memoryContainer.innerHTML = "<p>No registered devices available.</p>";

        return false;
    }

    // Select the most recently updated device by default.
    const latestSystem = [...systems].sort((a, b) =>
        new Date(b.server_received_at) - new Date(a.server_received_at)
    )[0];

    const deviceExists = systems.some(system =>
        system.device_id === selectedDeviceId
    );

    const previousDeviceId = selectedDeviceId;

    if (!deviceExists) {
        selectedDeviceId = latestSystem.device_id;
    }

    const options = systems.map(system => `
        <option value="${escapeHTML(system.device_id)}"
            ${system.device_id === selectedDeviceId ? "selected" : ""}>
            ${escapeHTML(system.hostname)}
        </option>
    `).join("");

    const existingSelect = document.getElementById("historyDeviceSelect");

    const optionsSignature = systems
        .map(system => `${system.device_id}:${system.hostname}`)
        .join("|");

    if (
        !existingSelect ||
        existingSelect.dataset.signature !== optionsSignature
    ) {
        cpuContainer.innerHTML = `
            <div class="history-toolbar">
                <label for="historyDeviceSelect">Select system:</label>
                <select id="historyDeviceSelect" class="history-select">
                    ${options}
                </select>
            </div>

            <div id="cpuHistoryPlot"></div>
        `;

        const select = document.getElementById("historyDeviceSelect");
        select.dataset.signature = optionsSignature;

        select.addEventListener("change", async event => {
            selectedDeviceId = event.target.value;
            historyRecords = [];
            lastHistoryFetch = 0;

            selectedServiceKey = null;
            mlWorkflowRecords = [];
            lastMLWorkflowFetch = 0;
            renderMLWorkflowHistory();

            updateMLServiceSelector(currentSystems);

            await loadDeviceHistory(true);
            await loadMLWorkflowHistory(true);
        });
    }

    if (!document.getElementById("memoryHistoryPlot")) {
        memoryContainer.innerHTML = `
            <div id="memoryHistoryPlot"></div>
        `;
    }

    return previousDeviceId !== selectedDeviceId;
}

// Update the ML workflow service selector.
function updateMLServiceSelector(systems) {
    const select = document.getElementById("mlServiceSelect");

    if (!select) return;

    const currentSystem = systems.find(
        system => system.device_id === selectedDeviceId
    );

    const services = currentSystem?.services || {};

    const serviceEntries = Object.entries(services);

    if (serviceEntries.length === 0) {
        select.innerHTML = '<option value="">No services available</option>';
        selectedServiceKey = null;
        return;
    }

    if (!serviceEntries.some(([key]) => key === selectedServiceKey)) {
        selectedServiceKey = serviceEntries[0][0];
    }

    select.innerHTML = serviceEntries.map(([key, service]) => `
        <option value="${escapeHTML(key)}"
            ${key === selectedServiceKey ? "selected" : ""}>
            ${escapeHTML(service.service || key)}
        </option>
    `).join("");

    select.onchange = async event => {
        selectedServiceKey = event.target.value;
        mlWorkflowRecords = [];
        lastMLWorkflowFetch = 0;
        await loadMLWorkflowHistory(true);
    };
}

// Display ML workflow history.
function renderMLWorkflowHistory() {
    const container = document.getElementById("mlWorkflowContainer");

    if (!container) return;

    if (mlWorkflowRecords.length === 0) {
        container.innerHTML = `
            <p class="empty-state">
                No ML workflow history available for this service.
            </p>
        `;
        return;
    }

    const records = [...mlWorkflowRecords]
        .reverse()
        .slice(0, ML_WORKFLOW_DISPLAY_LIMIT);

    container.innerHTML = records.map(record => {
        const diagnosis = record.diagnosis || {};
        const plan = record.recovery_plan || {};
        const execution = record.execution_result || {};

        const actions = Array.isArray(plan.proposed_actions)
            ? plan.proposed_actions
            : [];

        return `
            <div class="ml-workflow-actions">
                <div class="card-heading">
                    <h3>Observation #${escapeHTML(record.observation_id)}</h3>
                    <span>${escapeHTML(formatTime(record.server_received_at))}</span>
                </div>

                <div class="ml-workflow-content">
                    <div class="ml-workflow-item">
                        <h4>ML Diagnosis</h4>
                        <p>Fault: <strong>${escapeHTML(diagnosis.fault_type)}</strong></p>
                        <p>Confidence: <strong>${escapeHTML(diagnosis.confidence_percent)}%</strong></p>
                        <p>Severity: ${escapeHTML(diagnosis.severity)}</p>
                    </div>

                    <div class="ml-workflow-item">
                        <h4>Recovery Planning</h4>
                        <p>Approval required:
                            <strong>${plan.requires_human_approval ? "Yes" : "No"}</strong>
                        </p>
                        <p>${escapeHTML(plan.planning_reason)}</p>
                    </div>

                    <div class="ml-workflow-item">
                        <h4>Execution Result</h4>
                        <p>Status: <strong>${escapeHTML(execution.status)}</strong></p>
                        <p>${escapeHTML(execution.message)}</p>
                        <p>${escapeHTML(execution.verification?.message)}</p>
                    </div>
                </div>

                <div class="ml-workflow-item">
                    <h4>Proposed Recovery Actions</h4>
                    ${actions.length
                        ? `<ul>${actions.map(action =>
                            `<li>${escapeHTML(action)}</li>`
                        ).join("")}</ul>`
                        : "<p>No recovery actions proposed.</p>"
                    }
                </div>
            </div>
        `;
    }).join("");
}

// Fetch ML workflow history for the selected device and service.
async function loadMLWorkflowHistory(forceRefresh = false) {
    if (
        !selectedDeviceId ||
        !selectedServiceKey ||
        (mlWorkflowRequestInProgress && !forceRefresh)
    ) return;

    const currentTime = Date.now();

    if (
        !forceRefresh &&
        currentTime - lastMLWorkflowFetch < ML_WORKFLOW_REFRESH_INTERVAL
    ) {
        return;
    }

    const requestedDeviceId = selectedDeviceId;
    const requestedServiceKey = selectedServiceKey;
    const requestSequence = ++mlWorkflowRequestSequence;

    mlWorkflowRequestInProgress = true;

    try {
        const url =
            `${ML_WORKFLOW_API_URL}${encodeURIComponent(requestedDeviceId)}/` +
            `${encodeURIComponent(requestedServiceKey)}`;

        const response = await fetch(url, {
            method: "GET",
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(`ML workflow API returned HTTP ${response.status}`);
        }

        const data = await response.json();

        if (!Array.isArray(data.history)) {
            throw new Error("Unexpected ML workflow response format.");
        }

        if (
            requestSequence !== mlWorkflowRequestSequence ||
            requestedDeviceId !== selectedDeviceId ||
            requestedServiceKey !== selectedServiceKey
        ) {
            return;
        }

        mlWorkflowRecords = data.history;
        lastMLWorkflowFetch = Date.now();

        renderMLWorkflowHistory();

        console.log(
            "HEALIX ML workflow updated:",
            data.total_records,
            "records"
        );

    } catch (error) {
        console.error("ML workflow loading failed:", error);

        const container = document.getElementById("mlWorkflowContainer");

        if (container) {
            container.innerHTML = `
                <p class="empty-state">
                    Unable to load ML workflow history. Retrying...
                </p>
            `;
        }

    } finally {
        if (requestSequence === mlWorkflowRequestSequence) {
            mlWorkflowRequestInProgress = false;
        }
    }
}


// Generate a historical line chart using SVG.
function createHistoryChart(records, metric, title) {
    const validRecords = records.filter(record => {
        const value = Number(record[metric]);

        return (
            Number.isFinite(value) &&
            value >= 0 &&
            value <= 100 &&
            !Number.isNaN(new Date(record.server_received_at).getTime())
        );
    });

    if (validRecords.length === 0) {
        return `<p class="empty-state">No ${escapeHTML(title)} history available.</p>`;
    }

    const displayedRecords = validRecords.slice(-HISTORY_DISPLAY_LIMIT);

    const width = 760;
    const height = 280;

    const margin = {
        top: 20,
        right: 25,
        bottom: 48,
        left: 48
    };

    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;

    const points = displayedRecords.map((record, index) => {
        const value = Number(record[metric]);

        const x = displayedRecords.length === 1
            ? margin.left + plotWidth / 2
            : margin.left + (index / (displayedRecords.length - 1)) * plotWidth;

        const y = margin.top + ((100 - value) / 100) * plotHeight;

        return {
            x,
            y,
            value,
            timestamp: record.server_received_at
        };
    });

    const polyline = points
        .map(point => `${point.x},${point.y}`)
        .join(" ");

    const gridLines = [0, 25, 50, 75, 100].map(value => {
        const y = margin.top + ((100 - value) / 100) * plotHeight;

        return `
            <line
                x1="${margin.left}"
                y1="${y}"
                x2="${width - margin.right}"
                y2="${y}"
                stroke="#34465b"
                stroke-width="1"
                stroke-dasharray="4 5"
            />

            <text
                x="${margin.left - 10}"
                y="${y + 4}"
                text-anchor="end"
                fill="#a6b4c5"
                font-size="12"
            >${value}%</text>
        `;
    }).join("");

    const markerInterval = Math.max(1, Math.floor(points.length / 12));

    const markers = points.map((point, index) => {
        if (
            index % markerInterval !== 0 &&
            index !== points.length - 1
        ) {
            return "";
        }

        return `
            <circle
                cx="${point.x}"
                cy="${point.y}"
                r="3.5"
                fill="#22d3ee"
                stroke="#102235"
                stroke-width="1.5"
            >
                <title>${formatPercent(point.value)} - ${escapeHTML(formatTime(point.timestamp))}</title>
            </circle>
        `;
    }).join("");

    const labelIndexes = [
        0,
        Math.floor((points.length - 1) / 2),
        points.length - 1
    ];

    const timeLabels = [...new Set(labelIndexes)].map(index => {
        const point = points[index];
        const date = new Date(point.timestamp);

        return `
            <text
                x="${point.x}"
                y="${height - 12}"
                text-anchor="middle"
                fill="#a6b4c5"
                font-size="11"
            >${escapeHTML(date.toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit"
            }))}</text>
        `;
    }).join("");

    const latestValue = points[points.length - 1].value;

    return `
        <div class="history-chart">
            <div class="history-chart-summary">
                <span>${escapeHTML(title)}</span>
                <strong>${formatPercent(latestValue)}</strong>
            </div>

            <svg
                viewBox="0 0 ${width} ${height}"
                role="img"
                aria-label="${escapeHTML(title)} historical performance chart"
                style="width: 100%; height: auto;"
            >
                ${gridLines}

                <polyline
                    points="${polyline}"
                    fill="none"
                    stroke="#22d3ee"
                    stroke-width="3"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                />

                ${markers}
                ${timeLabels}
            </svg>

            <p class="history-chart-caption">
                Showing the latest ${displayedRecords.length} records
                out of ${validRecords.length} available records.
            </p>
        </div>
    `;
}

// Render both historical charts.
function renderHistoryCharts() {
    const cpuPlot = document.getElementById("cpuHistoryPlot");
    const memoryPlot = document.getElementById("memoryHistoryPlot");

    if (!cpuPlot || !memoryPlot) return;

    cpuPlot.innerHTML = createHistoryChart(
        historyRecords,
        "cpu_usage_percent",
        "CPU Usage"
    );

    memoryPlot.innerHTML = createHistoryChart(
        historyRecords,
        "memory_percent",
        "Memory Usage"
    );
}

// Retrieve historical data for the selected device.
async function loadDeviceHistory(forceRefresh = false) {
    if (!selectedDeviceId || historyRequestInProgress) return;

    const currentTime = Date.now();

    if (
        !forceRefresh &&
        currentTime - lastHistoryFetch < HISTORY_REFRESH_INTERVAL
    ) {
        return;
    }

    historyRequestInProgress = true;

    try {
        const response = await fetch(
            `${HISTORY_API_URL}${encodeURIComponent(selectedDeviceId)}`,
            {
                method: "GET",
                cache: "no-store"
            }
        );

        if (!response.ok) {
            throw new Error(`History API returned HTTP ${response.status}`);
        }

        const data = await response.json();

        if (!Array.isArray(data.history)) {
            throw new Error("Unexpected history response format.");
        }

        historyRecords = data.history;
        lastHistoryFetch = Date.now();

        renderHistoryCharts();

        console.log(
            "HEALIX historical analytics updated:",
            data.total_records,
            "records"
        );

    } catch (error) {
        console.error("Historical analytics loading failed:", error);

        const cpuPlot = document.getElementById("cpuHistoryPlot");
        const memoryPlot = document.getElementById("memoryHistoryPlot");

        if (cpuPlot) {
            cpuPlot.innerHTML = `
                <p class="empty-state">Unable to load CPU history. Retrying...</p>
            `;
        }

        if (memoryPlot) {
            memoryPlot.innerHTML = `
                <p class="empty-state">Unable to load memory history. Retrying...</p>
            `;
        }

    } finally {
        historyRequestInProgress = false;
    }
}

// Update the analytics section.
// Update the analytics section.
async function updateCharts(systems) {
    const deviceChanged = updateHistorySelector(systems);

    if (!selectedDeviceId) return;

    if (deviceChanged) {
        historyRecords = [];
        lastHistoryFetch = 0;

        selectedServiceKey = null;
        mlWorkflowRecords = [];
        lastMLWorkflowFetch = 0;
    }

    updateMLServiceSelector(systems);

    await loadDeviceHistory(deviceChanged);
    await loadMLWorkflowHistory(deviceChanged);
}

// Fetch information from Flask.
async function loadDashboard() {
    try {
        const response = await fetch(API_URL, {
            method: "GET",
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(`Server returned HTTP ${response.status}`);
        }

        const data = await response.json();

        if (!Array.isArray(data.systems)) {
            throw new Error("Unexpected backend response format.");
        }

        const systems = data.systems;
        currentSystems = systems;

        updateOverview(systems);
        updateSystemsTable(systems);
        updateServices(systems);
        updateAlerts(systems);

        await updateCharts(systems);

        console.log(
            "HEALIX dashboard updated:",
            new Date().toLocaleTimeString()
        );

    } catch (error) {
        console.error("Dashboard loading failed:", error);

        document.getElementById("systemsTableBody").innerHTML = `
            <tr>
                <td colspan="5" class="empty-state">
                    Unable to load system data. Retrying...
                </td>
            </tr>
        `;
    }
}

// Initial load.
loadDashboard();

// Refresh live dashboard every five seconds.
setInterval(loadDashboard, REFRESH_INTERVAL);
