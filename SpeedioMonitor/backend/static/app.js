
const wsUrl = `ws://${window.location.host}/ws`;
const ws = new WebSocket(wsUrl);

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
    updateStatus(true);
};

ws.onclose = () => {
    console.log("WebSocket Disconnected");
    updateStatus(false);
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    render(data);
};

function updateStatus(connected) {
    if (connected) {
        els.status.textContent = "CONNECTED";
        els.status.classList.remove('disconnected');
        els.status.classList.add('connected');
    } else {
        els.status.textContent = "DISCONNECTED";
        els.status.classList.remove('connected');
        els.status.classList.add('disconnected');
    }
}

function render(data) {
    if (!data || data.status !== "Connected") {
        // Optional: dims controls or show error
        if (data.error) console.warn("Backend Error:", data.error);
        return;
    }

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
