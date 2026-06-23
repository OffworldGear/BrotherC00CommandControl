const wsUrl = `ws://${window.location.host}/ws`;
const ws = new WebSocket(wsUrl);

function logToScreen(msg) {
    const logEl = document.getElementById('debug-log');
    if (logEl) {
        logEl.textContent = msg;
    }
}

// DOM Elements
const els = {
    status: document.getElementById('connection-status'),
    posX: document.getElementById('pos-x'),
    posY: document.getElementById('pos-y'),
    posZ: document.getElementById('pos-z'),
    posA: document.getElementById('pos-a'),
    spindleRpm: document.getElementById('spindle-rpm'),
    loadBar: document.getElementById('load-bar'),
    loadVal: document.getElementById('load-val'),
    progNum: document.getElementById('prog-num'),
    progFileName: document.getElementById('prog-file-name'),
    mode: document.getElementById('mach-mode'),
    modals: document.getElementById('modals-container'),
    toolCur: document.getElementById('tool-cur'),
    toolNext: document.getElementById('tool-next'),
    stateCard: document.getElementById('mach-state-card'),
    stateDisplay: document.getElementById('mach-state-display'),
    stateDetails: document.getElementById('mach-state-details'),
    timeOn: document.getElementById('time-on'),
    timeCutting: document.getElementById('time-cutting')
};

let wsConnected = false;

ws.onopen = () => {
    console.log("WebSocket Connected");
    logToScreen("WS Connected");
    wsConnected = true;
    updateStatus("Connected");
};

ws.onclose = () => {
    console.log("WebSocket Disconnected");
    logToScreen("WS Disconnected");
    wsConnected = false;
    updateStatus("Disconnected");
    updateMachineState(null);
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    logToScreen(`RX Data. Status: ${data.status}`);
    render(data);
};

function updateStatus(statusStr) {
    els.status.textContent = statusStr || "NO DATA";

    if (statusStr === "Connected") {
        els.status.classList.remove('disconnected');
        els.status.classList.add('connected');
    } else {
        els.status.classList.remove('connected');
        els.status.classList.add('disconnected');
    }
}

function updateMachineState(data) {
    if (!wsConnected || !data || data.status === "Disconnected") {
        els.stateDisplay.textContent = "OFFLINE";
        els.stateDisplay.className = "state-badge-large disconnected";
        els.stateDetails.textContent = "CNC Controller disconnected or unreachable.";
        return;
    }

    const hasAlarms = data.active_alarms && data.active_alarms !== "None";
    const hasWarnings = data.active_warnings && data.active_warnings !== "None";

    if (data.alarm_active === 1 || hasAlarms) {
        els.stateDisplay.textContent = "ALARM / ERROR";
        els.stateDisplay.className = "state-badge-large error";
        els.stateDetails.innerHTML = `<strong>Active Alarm(s):</strong> ${data.active_alarms || "System alarm triggered"}`;
    } else if (data.feed_hold === 1) {
        els.stateDisplay.textContent = "FEED HOLD";
        els.stateDisplay.className = "state-badge-large warning";
        els.stateDetails.textContent = "Automatic cycle paused (Feed Hold switch active).";
    } else if (hasWarnings) {
        els.stateDisplay.textContent = "WARNING";
        els.stateDisplay.className = "state-badge-large warning";
        els.stateDetails.innerHTML = `<strong>Warning(s):</strong> ${data.active_warnings}`;
    } else if (data.cycle_running === 1) {
        els.stateDisplay.textContent = "RUNNING";
        els.stateDisplay.className = "state-badge-large running";
        els.stateDetails.textContent = "NC G-code program actively executing.";
    } else if (data.auto_mode === 1) {
        els.stateDisplay.textContent = "AUTO IDLE";
        els.stateDisplay.className = "state-badge-large auto-idle";
        els.stateDetails.textContent = "Machine in Auto (Memory) mode; waiting for Cycle Start.";
    } else if (data.nc_ready === 1) {
        els.stateDisplay.textContent = "READY / IDLE";
        els.stateDisplay.className = "state-badge-large ready";
        els.stateDetails.textContent = "NC ready; manual or MDI operations permitted.";
    } else {
        els.stateDisplay.textContent = "CONNECTED";
        els.stateDisplay.className = "state-badge-large connected";
        els.stateDetails.textContent = "Machine online; awaiting state update.";
    }
}

function render(data) {
    if (data.status) updateStatus(data.status);
    updateMachineState(data);

    if (!data) return;

    // Position
    if (data.position_x !== undefined) els.posX.textContent = formatAxis(data.position_x);
    if (data.position_y !== undefined) els.posY.textContent = formatAxis(data.position_y);
    if (data.position_z !== undefined) els.posZ.textContent = formatAxis(data.position_z);
    if (data.position_a !== undefined) els.posA.textContent = formatAxis(data.position_a);

    // Spindle & Load
    if (data.spindle_rpm !== undefined) {
        els.spindleRpm.textContent = Math.round(data.spindle_rpm);
    }
    
    if (data.spindle_load !== undefined) {
        const load = data.spindle_load;
        els.loadVal.textContent = load.toFixed(0) + "%";
        els.loadBar.style.width = Math.min(load, 100) + "%";

        if (load > 90) els.loadBar.style.backgroundColor = "var(--danger)";
        else els.loadBar.style.backgroundColor = "var(--accent)";
    }

    // Status / Program
    if (data.program_number !== undefined) {
        const progNumInt = Math.round(data.program_number);
        els.progNum.textContent = progNumInt;
        
        // Padded filename formatting: e.g. 700 -> O0700
        const paddedProg = "O" + String(progNumInt).padStart(4, '0');
        els.progFileName.textContent = `Currently Running ${paddedProg}`;
    }
    
    if (data.machine_mode_text !== undefined) els.mode.textContent = data.machine_mode_text;

    // Tools
    if (data.tool_current !== undefined) els.toolCur.textContent = "T" + data.tool_current;
    if (data.tool_next !== undefined) els.toolNext.textContent = "T" + data.tool_next;

    // Times
    if (data.power_on_time !== undefined) els.timeOn.textContent = data.power_on_time;
    if (data.operation_time !== undefined) els.timeCutting.textContent = data.operation_time;
}

function formatAxis(val) {
    if (val === undefined || val === null) return "0.000";
    return Number(val).toFixed(3);
}
