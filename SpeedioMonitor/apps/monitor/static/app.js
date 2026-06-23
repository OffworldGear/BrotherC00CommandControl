
const wsUrl = `ws://${window.location.host}/ws`;
const ws = new WebSocket(wsUrl);


function logToScreen(msg) {
    const logEl = document.getElementById('debug-log');
    if (logEl) {
        logEl.textContent = msg;
        // Optional: Append for history but replace is cleaner for status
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
    mode: document.getElementById('mach-mode'),
    modals: document.getElementById('modals-container'),
    toolCur: document.getElementById('tool-cur'),
    toolNext: document.getElementById('tool-next')
};

ws.onopen = () => {
    console.log("WebSocket Connected");
    logToScreen("WS Connected");
    updateStatus("Connected");
};

ws.onclose = () => {
    console.log("WebSocket Disconnected");
    logToScreen("WS Disconnected");
    updateStatus("Disconnected");
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    logToScreen(`RX Data. Status: ${data.status}`);
    render(data);
};

// function updateStatus(connected) {
//     if (connected) {
//         els.status.textContent = "CONNECTED";
//         els.status.classList.remove('disconnected');
//         els.status.classList.add('connected');
//     } else {
//         els.status.textContent = "DISCONNECTED";
//         els.status.classList.remove('connected');
//         els.status.classList.add('disconnected');
//     }
// }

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

function render(data) {
    // Debug
    // console.log("Data RX:", data); 

    // Update Badge based on backend status
    if (data.status) updateStatus(data.status);

    // Skip error check for now to force render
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

        // Color changes based on load
        if (load > 90) els.loadBar.style.backgroundColor = "var(--danger)";
        else els.loadBar.style.backgroundColor = "var(--accent)";
    }

    // Status
    if (data.program_number !== undefined) els.progNum.textContent = data.program_number;
    if (data.machine_mode_text !== undefined) els.mode.textContent = data.machine_mode_text;

    // Tools
    if (data.tool_current !== undefined) els.toolCur.textContent = "T" + data.tool_current;
    if (data.tool_next !== undefined) els.toolNext.textContent = "T" + data.tool_next;
}

function formatAxis(val) {
    if (val === undefined || val === null) return "0.000";
    return Number(val).toFixed(3);
}
