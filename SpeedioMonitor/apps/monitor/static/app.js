const wsUrl = `ws://${window.location.host}/ws`;
let ws = new WebSocket(wsUrl);

function checkTempAlarms() {
    // If you want front-end local temp logic...
}

function toggleAlarmLegend() {
    const modal = document.getElementById('alarm-legend-modal');
    if (modal.style.display === "none") {
        modal.style.display = "block";
    } else {
        modal.style.display = "none";
    }
}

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
    blockRunning: document.getElementById('block-running'),
    execState: document.getElementById('exec-state'),
    torques: document.getElementById('torques'),
    tempControl: document.getElementById('temp-control'),
    cmdStf: document.getElementById('cmd-stf'),
    progLoaded: document.getElementById('prog-loaded'),
    progRunning: document.getElementById('prog-running'),
    timeOn: document.getElementById('time-on'),
    timeCutting: document.getElementById('time-cutting'),
    
    // Tool Library Elements
    pocketGrid: document.getElementById('pocket-grid-container'),
    toolSearch: document.getElementById('tool-search'),
    inventoryList: document.getElementById('inventory-list-container'),
    profileSelect: document.getElementById('profile-select'),
    safetyWarningBanner: document.getElementById('safety-warning-banner'),
    safetyBannerIcon: document.getElementById('safety-banner-icon'),
    safetyBannerText: document.getElementById('safety-banner-text'),
    spindleToolNum: document.getElementById('spindle-tool-num'),
    spindleToolName: document.getElementById('spindle-tool-name'),
    spindleToolDesc: document.getElementById('spindle-tool-desc'),
    
    // Editor Form
    formTitle: document.getElementById('form-title'),
    toolEditorForm: document.getElementById('tool-editor-form'),
    toolNoInput: document.getElementById('tool-no-input'),
    toolNameInput: document.getElementById('tool-name-input'),
    toolDiaInput: document.getElementById('tool-dia-input'),
    toolFlutesInput: document.getElementById('tool-flutes-input'),
    toolLifeInput: document.getElementById('tool-life-input'),
    toolGroupInput: document.getElementById('tool-group-input'),
    toolNotesInput: document.getElementById('tool-notes-input')
};

let wsConnected = false;
let shouldReconnect = true;
let activeTab = 'dashboard';
let masterTools = {};     // Master tool library dict (1-99)
let libraryTools = {};    // Alias for tab switching check
let magazineState = {};   // Machine pocket mapping from ATCTL
let selectedToolNo = null;

// WebSocket setup
function connectWS() {
    ws = new WebSocket(wsUrl);
    ws.onopen = () => {
        console.log("WebSocket Connected");
        logToScreen("WS Connected");
        wsConnected = true;
        updateStatus("Connected");
        const btn = document.getElementById('btn-toggle-connection');
        if (btn) btn.textContent = "Disconnect";
    };

    ws.onclose = () => {
        console.log("WebSocket Disconnected");
        logToScreen("WS Disconnected");
        wsConnected = false;
        updateStatus("Disconnected");
        updateMachineState(null);
        const btn = document.getElementById('btn-toggle-connection');
        if (btn) btn.textContent = "Connect";
        if (shouldReconnect) {
            setTimeout(connectWS, 3000); // Auto reconnect
        }
    };

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        render(data);
    };
}
connectWS();

function toggleConnection() {
    if (wsConnected) {
        shouldReconnect = false;
        fetch('/api/machine/pause', {method: 'POST'}).catch(e => console.error(e));
        if (ws) ws.close();
    } else {
        shouldReconnect = true;
        fetch('/api/machine/resume', {method: 'POST'}).catch(e => console.error(e));
        connectWS();
    }
}

function updateStatus(statusStr) {
    els.status.textContent = statusStr || "NO DATA";
    if (statusStr === "Connected") {
        els.status.className = 'status-badge connected';
    } else {
        els.status.className = 'status-badge disconnected';
    }
}

function updateMachineState(data) {
    if (!wsConnected || !data || data.status === "Disconnected") {
        els.stateDisplay.textContent = "OFFLINE";
        els.stateDisplay.className = "state-badge-large disconnected";
        els.stateDetails.textContent = "CNC Controller disconnected or unreachable.";
        return;
    }

    const hasAlarms = data.active_alarms && Array.isArray(data.active_alarms) && data.active_alarms.length > 0;
    const hasWarnings = data.active_warnings && data.active_warnings !== "None";

    if (data.alarm_active === 1 || hasAlarms) {
        let maxStopLevel = 1;
        let alarmDetails = "";
        
        if (hasAlarms) {
            maxStopLevel = Math.max(...data.active_alarms.map(a => a.stop_level));
            alarmDetails = data.active_alarms.map(a => `[Stop: ${a.stop_level} | Cancel: ${a.cancel_level}] ${a.code} - ${a.message}`).join("<br>");
        } else {
            maxStopLevel = 5;
            alarmDetails = "System alarm triggered";
        }
        
        if (maxStopLevel === 1) {
            // Stop Level 1: Warning, no flash (yellow)
            els.stateDisplay.textContent = "WARNING";
            els.stateDisplay.className = "state-badge-large warning";
            els.stateDetails.innerHTML = `<strong>System Warning(s):</strong><br> ${alarmDetails}`;
        } else if (maxStopLevel === 2) {
            // Stop Level 2: Yellow, no flash
            els.stateDisplay.textContent = "ALARM (SL2)";
            els.stateDisplay.className = "state-badge-large warning";
            els.stateDetails.innerHTML = `<strong>Active Alarm(s):</strong><br> ${alarmDetails}`;
        } else if (maxStopLevel === 3) {
            // Stop Level 3: Orange, flash
            els.stateDisplay.textContent = "ALARM (SL3)";
            els.stateDisplay.className = "state-badge-large error-level-3";
            els.stateDetails.innerHTML = `<strong>Active Alarm(s):</strong><br> ${alarmDetails}`;
        } else {
            // Stop Level 4/5: Red, flash
            els.stateDisplay.textContent = "ALARM / ERROR";
            els.stateDisplay.className = "state-badge-large error";
            els.stateDetails.innerHTML = `<strong>Active Alarm(s):</strong><br> ${alarmDetails}`;
        }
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

// Render data streams
function render(data) {
    if (data.status) updateStatus(data.status);
    updateMachineState(data);

    if (!data) return;

    // Position Readout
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

    if (data.program_number !== undefined) {
        const progNumInt = Math.round(data.program_number);
        els.progNum.textContent = progNumInt;
        
        const paddedProg = "O" + String(progNumInt).padStart(4, '0');
        if (els.progLoaded) els.progLoaded.textContent = paddedProg;
        
        // Use program_number as loaded, program_running as running
        if (data.program_running !== undefined) {
            const runInt = Math.round(data.program_running);
            els.progRunning.textContent = "O" + String(runInt).padStart(4, '0');
            els.progFileName.textContent = `Running O${String(runInt).padStart(4, '0')}`;
            
            if (data.cycle_running === 1) {
                if (data.alarm_active === 1 || (Array.isArray(data.active_alarms) && data.active_alarms.length > 0)) {
                    els.execState.textContent = "EXECUTING (WARNING)";
                } else {
                    els.execState.textContent = "EXECUTING";
                }
            } else if (data.machine_mode_text && data.machine_mode_text.startsWith("ALARM")) {
                els.execState.textContent = "INTERRUPTED (ALARM)";
            } else if (data.feed_hold === 1) {
                els.execState.textContent = "FEED HOLD";
            } else {
                els.execState.textContent = "IDLE";
            }
        }
    }
    
    if (data.block_running !== undefined && els.blockRunning) els.blockRunning.textContent = data.block_running;
    if (data.torque_x !== undefined && els.torques) els.torques.textContent = `X:${data.torque_x}% Y:${data.torque_y}% Z:${data.torque_z}%`;
    if (data.temp_control !== undefined && els.tempControl) els.tempControl.textContent = data.temp_control + "°C";
    if (data.spindle_rpm_cmd !== undefined && els.cmdStf) els.cmdStf.textContent = `S:${data.spindle_rpm_cmd} T:${data.tool_cmd} F:${data.feed_cmd}`;
    
    if (data.machine_mode_text !== undefined) els.mode.textContent = data.machine_mode_text;

    // Tools basic
    if (data.tool_current !== undefined && data.tool_current !== null) els.toolCur.textContent = "T" + data.tool_current;
    if (data.tool_next !== undefined) {
        if (data.tool_next !== null) els.toolNext.textContent = "T" + data.tool_next;
        else els.toolNext.textContent = "T0";
    }

    // Light Tower Update (Synthesized from existing states if physical Y-relays fail)
    let maxStopLevel = 0;
    if (data.active_alarms && Array.isArray(data.active_alarms) && data.active_alarms.length > 0) {
        maxStopLevel = Math.max(...data.active_alarms.map(a => a.stop_level));
    } else if (data.alarm_active === 1) {
        maxStopLevel = 5;
    }
    
    const isRed = (maxStopLevel >= 3);
    const isGreen = (data.cycle_running === 1 && !isRed);
    const isYellow = (!isGreen && !isRed);

    const lampRed = document.getElementById("lamp-red");
    const lampYellow = document.getElementById("lamp-yellow");
    const lampGreen = document.getElementById("lamp-green");
    
    if (lampRed) {
        if (isRed) lampRed.classList.add("active");
        else lampRed.classList.remove("active");
    }
    if (lampYellow) {
        if (isYellow) lampYellow.classList.add("active");
        else lampYellow.classList.remove("active");
    }
    if (lampGreen) {
        if (isGreen) lampGreen.classList.add("active");
        else lampGreen.classList.remove("active");
    }


    // Times
    if (data.power_on_time !== undefined) els.timeOn.textContent = data.power_on_time;
    if (data.operation_time !== undefined) els.timeCutting.textContent = data.operation_time;

    // The backend now provides masterTools and magazineState via REST API endpoints.
    // However, the websocket will still provide live updates for the spindle tool.
    if (data.tool_current !== undefined && data.tool_current !== null) {
        magazineState["spindle"] = data.tool_current;
    }
    
    // We no longer blindly overwrite masterTools or magazineState with empty data.tools or data.magazine objects
    // from the websocket payload, because that clears the data we fetched via the REST APIs.
    if (data.tools && Object.keys(data.tools).length > 0) {
        masterTools = data.tools;
    }
    if (data.magazine && Object.keys(data.magazine.pockets || {}).length > 0) {
        magazineState = data.magazine;
    }

    if (activeTab === 'tools') {
        renderSpindleTool();
        renderPocketGrid();
        renderToolList();
    }
}

function formatAxis(val) {
    if (val === undefined || val === null) return "0.000";
    return Number(val).toFixed(3);
}

// Tab switcher
function switchTab(tabId) {
    activeTab = tabId;
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(content => content.style.display = 'none');
    
    document.getElementById(`tab-btn-${tabId}`).classList.add('active');
    document.getElementById(`tab-${tabId}`).style.display = 'block';

    if(tabId === 'tools' && Object.keys(libraryTools).length === 0) {
        fetchTools();
    }
    
    if(tabId === 'files') {
        loadFtpConfig();
        refreshFiles();
    }
}

function syncToolLibrary() {
    const btn = document.getElementById('btn-sync-ftp');
    if (btn) {
        btn.disabled = true;
        btn.textContent = "Syncing...";
    }
    fetch('/api/tools/sync', { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            console.log('Tool Sync Triggered', data);
            setTimeout(() => {
                if (btn) {
                    btn.disabled = false;
                    btn.textContent = "Sync Tool Library";
                }
                fetchTools(); // Refresh tools after sync
            }, 1000);
        })
        .catch(err => {
            console.error(err);
            if (btn) {
                btn.disabled = false;
                btn.textContent = "Sync Tool Library";
            }
        });
}

function fetchTools() {
    fetch('/api/tools')
        .then(res => res.json())
        .then(data => {
            // Convert list to dictionary keyed by tool_number
            masterTools = {};
            data.forEach(t => { masterTools[t.tool_number] = t; });
            libraryTools = masterTools;
            renderToolList();
            renderPocketGrid();
            renderSpindleTool();
        })
        .catch(err => console.error("Error fetching tools:", err));
        
    fetch('/api/magazine')
        .then(res => res.json())
        .then(data => {
            magazineState = data;
            renderPocketGrid();
            renderSpindleTool();
        })
        .catch(err => console.error("Error fetching magazine:", err));
}

// Initial Load
document.addEventListener('DOMContentLoaded', () => {
    // Initial fetch
    // fetchTools();
});

// --- File Manager Logic ---
let localFiles = [];
let remoteFiles = [];
let selectedLocal = null;
let selectedRemote = null;

async function loadFtpConfig() {
    try {
        const resp = await fetch('/api/ftp/config');
        if (resp.ok) {
            const data = await resp.json();
            document.getElementById('ftp-local-dir').value = data.local_dir;
        }
    } catch(e) { console.error(e); }
}

async function saveLocalDir() {
    const d = document.getElementById('ftp-local-dir').value;
    try {
        await fetch('/api/ftp/config', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({local_dir: d})
        });
        refreshFiles();
    } catch(e) { console.error(e); }
}

async function refreshFiles() {
    loadLocalFiles();
    loadRemoteFiles();
}

async function loadLocalFiles() {
    try {
        const resp = await fetch('/api/ftp/local_list');
        localFiles = await resp.json();
        renderFiles('local-files-table', localFiles, 'local');
    } catch(e) { console.error(e); }
}

async function loadRemoteFiles() {
    try {
        const resp = await fetch('/api/ftp/remote_list');
        const data = await resp.json();
        if (data.error) {
            console.error('Error loading remote files: ' + data.error);
            remoteFiles = [];
        } else {
            remoteFiles = data;
        }
        renderFiles('remote-files-table', remoteFiles, 'remote');
    } catch(e) { console.error(e); }
}

function renderFiles(tableId, filesList, type) {
    const tbody = document.getElementById(tableId).querySelector('tbody');
    tbody.innerHTML = '';
    
    filesList.forEach(f => {
        const tr = document.createElement('tr');
        if ((type === 'local' && selectedLocal === f.name) || 
            (type === 'remote' && selectedRemote === f.name)) {
            tr.classList.add('selected');
        }
        
        tr.onclick = () => {
            if (type === 'local') {
                selectedLocal = f.name;
            } else {
                selectedRemote = f.name;
            }
            renderFiles('local-files-table', localFiles, 'local');
            renderFiles('remote-files-table', remoteFiles, 'remote');
        };
        
        const tdName = document.createElement('td');
        tdName.textContent = f.is_dir ? `[DIR] ${f.name}` : f.name;
        
        const tdSize = document.createElement('td');
        tdSize.textContent = f.is_dir ? '' : f.size;
        
        tr.appendChild(tdName);
        tr.appendChild(tdSize);
        tbody.appendChild(tr);
    });
}

async function uploadSelected() {
    if (!selectedLocal) return alert("Select a local file to upload.");
    try {
        const resp = await fetch('/api/ftp/upload', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({filename: selectedLocal})
        });
        const data = await resp.json();
        if(data.error) alert(data.error);
        else refreshFiles();
    } catch(e) { console.error(e); }
}

async function downloadSelected() {
    if (!selectedRemote) return alert("Select a remote file to download.");
    try {
        const resp = await fetch('/api/ftp/download', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({filename: selectedRemote})
        });
        const data = await resp.json();
        if(data.error) alert(data.error);
        else refreshFiles();
    } catch(e) { console.error(e); }
}

async function deleteLocalSelected() {
    if (!selectedLocal) return;
    if (!confirm(`Delete local file ${selectedLocal}?`)) return;
    try {
        await fetch('/api/ftp/delete_local', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({filename: selectedLocal})
        });
        selectedLocal = null;
        refreshFiles();
    } catch(e) { console.error(e); }
}

async function deleteRemoteSelected() {
    if (!selectedRemote) return;
    if (!confirm(`Delete remote file ${selectedRemote}?`)) return;
    try {
        const resp = await fetch('/api/ftp/delete_remote', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({filename: selectedRemote})
        });
        const data = await resp.json();
        if(data.error) alert(data.error);
        else {
            selectedRemote = null;
            refreshFiles();
        }
    } catch(e) { console.error(e); }
}

// Tool Library Logic
// Now completely driven by WebSocket data


// Render Spindle Tool
function renderSpindleTool() {
    const spindleToolNo = magazineState["spindle"];
    if (spindleToolNo) {
        const tool = masterTools[spindleToolNo];
        els.spindleToolNum.textContent = `T${spindleToolNo}`;
        els.spindleToolName.textContent = tool ? tool.name : "Unknown CNC Tool";
        els.spindleToolDesc.textContent = tool ? `Length Offset: ${tool.length_offset}` : "No offline description";
    } else {
        els.spindleToolNum.textContent = "T0";
        els.spindleToolName.textContent = "Empty Spindle";
        els.spindleToolDesc.textContent = "---";
    }
}

// Render 21 Pocket Grid
function renderPocketGrid() {
    els.pocketGrid.innerHTML = '';
    
    for (let p = 1; p <= 21; p++) {
        // Machine actual state from ATCTL
        const actualToolNo = magazineState.pockets ? magazineState.pockets[p] : null;
        const tool = actualToolNo ? masterTools[actualToolNo] : null;
        
        const cell = document.createElement('div');
        cell.className = 'pocket-cell';
        cell.dataset.pocket = p;
        
        // Pocket header
        const header = document.createElement('div');
        header.className = 'pocket-number';
        header.textContent = `POCKET ${p}`;
        cell.appendChild(header);

        // Tool ID
        const toolNumDiv = document.createElement('div');
        toolNumDiv.className = 'pocket-tool-val';
        toolNumDiv.textContent = actualToolNo ? `T${actualToolNo}` : 'EMPTY';
        cell.appendChild(toolNumDiv);

        // Tool description
        const details = document.createElement('div');
        details.className = 'pocket-details';
        details.textContent = tool ? tool.name : (actualToolNo ? 'Unknown Tool' : '---');
        cell.appendChild(details);

        // Wear compensation
        if (tool && tool.wear_offset !== undefined) {
            const wearDiv = document.createElement('div');
            wearDiv.className = 'pocket-wear';
            wearDiv.textContent = `Wear: ${tool.wear_offset.toFixed(4)}`;
            wearDiv.style.fontSize = '12px';
            wearDiv.style.color = 'var(--text-dim)';
            wearDiv.style.marginTop = '4px';
            cell.appendChild(wearDiv);
        }

        // Tool Life Bar
        if (tool && tool.max_life_minutes > 0) {
            const lifeContainer = document.createElement('div');
            lifeContainer.className = 'pocket-life';
            lifeContainer.style.width = '100%';
            lifeContainer.style.height = '6px';
            lifeContainer.style.marginTop = '8px';
            lifeContainer.style.position = 'relative';
            
            const progress = document.createElement('div');
            progress.className = 'pocket-life-bar';
            
            // Calculate percentage (used vs max)
            const lifePct = Math.min(100, (tool.current_life_minutes / tool.max_life_minutes) * 100);
            const remainingPct = 100 - lifePct;
            
            const fill = document.createElement('div');
            fill.className = 'pocket-life-fill';
            fill.style.width = `${lifePct}%`;
            
            // If less than 10% remaining life, make it red (expired class)
            if (remainingPct <= 10) fill.classList.add('expired');
            else if (remainingPct <= 20) fill.classList.add('warning');
            
            progress.appendChild(fill);
            lifeContainer.appendChild(progress);
            cell.appendChild(lifeContainer);
            cell.title = `Life: ${tool.current_life_minutes.toFixed(1)} / ${tool.max_life_minutes.toFixed(1)} mins (${remainingPct.toFixed(0)}% remaining)`;
        }

        els.pocketGrid.appendChild(cell);
    }
}

// Master Inventory List render
function renderToolList() {
    els.inventoryList.innerHTML = '';
    const q = els.toolSearch.value.toLowerCase();
    
    const toolsArray = Object.values(masterTools);
    const displayList = toolsArray.filter(t => t.name.toLowerCase().includes(q) || String(t.tool_number).includes(q));
    
    // Sort by tool number
    displayList.sort((a, b) => a.tool_number - b.tool_number);
    
    displayList.forEach(tool => {
        const item = document.createElement('div');
        item.className = 'inventory-item';
        
        const left = document.createElement('div');
        left.className = 'item-left';
        
        const tNum = document.createElement('span');
        tNum.className = 'item-t-num';
        tNum.textContent = `T${tool.tool_number}`;
        
        const name = document.createElement('span');
        name.className = 'item-name';
        name.textContent = tool.name;
        
        left.appendChild(tNum);
        left.appendChild(name);
        
        const right = document.createElement('div');
        right.className = 'item-right';
        right.style.display = 'flex';
        right.style.gap = '20px';
        right.style.alignItems = 'center';

        const offsetStr = document.createElement('span');
        offsetStr.textContent = `Len: ${tool.length_offset.toFixed(4)} | Wear: ${tool.wear_offset.toFixed(4)}`;
        right.appendChild(offsetStr);
        
        if (tool.max_life_minutes > 0) {
            const lifeContainer = document.createElement('div');
            lifeContainer.className = 'pocket-life';
            lifeContainer.style.width = '100px';
            lifeContainer.style.height = '8px';
            lifeContainer.style.display = 'inline-block';
            lifeContainer.style.position = 'relative';
            lifeContainer.title = `Life: ${tool.current_life_minutes.toFixed(1)} / ${tool.max_life_minutes.toFixed(1)} mins`;
            
            const progress = document.createElement('div');
            progress.className = 'pocket-life-bar';
            
            const lifePct = Math.min(100, (tool.current_life_minutes / tool.max_life_minutes) * 100);
            
            const fill = document.createElement('div');
            fill.className = 'pocket-life-fill';
            fill.style.width = `${lifePct}%`;
            
            if (lifePct >= 100) fill.classList.add('expired');
            else if (lifePct >= 80) fill.classList.add('warning');
            
            progress.appendChild(fill);
            lifeContainer.appendChild(progress);
            right.appendChild(lifeContainer);
        }

        item.appendChild(left);
        item.appendChild(right);
        els.inventoryList.appendChild(item);
    });
}
