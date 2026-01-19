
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
    if (data.pos) {
        els.posX.textContent = formatAxis(data.pos.x);
        els.posY.textContent = formatAxis(data.pos.y);
        els.posZ.textContent = formatAxis(data.pos.z);
        els.posA.textContent = formatAxis(data.pos.a);
    }

    // Spindle & Load
    if (data.load) {
        els.spindleRpm.textContent = Math.round(data.load.spindle_rpm || 0);

        const load = data.load.spindle_load || 0;
        els.loadVal.textContent = load.toFixed(0) + "%";
        els.loadBar.style.width = Math.min(load, 100) + "%";

        // Color changes based on load
        if (load > 90) els.loadBar.style.backgroundColor = "var(--danger)";
        else els.loadBar.style.backgroundColor = "var(--accent)";
    }

    // Status
    if (data.machine) {
        els.progNum.textContent = data.machine.program || "----";
        els.mode.textContent = data.machine.mode || "----";
    }

    // Tools
    if (data.tools) {
        els.toolCur.textContent = "T" + (data.tools.current || 0);
        els.toolNext.textContent = "T" + (data.tools.next || 0);
    }
}

function formatAxis(val) {
    if (val === undefined || val === null) return "0.000";
    return Number(val).toFixed(3);
}
