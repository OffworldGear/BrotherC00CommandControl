const wsUrl = `ws://${window.location.host}/ws`;
let ws = new WebSocket(wsUrl);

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
let activeTab = 'dashboard';
let masterTools = [];     // Master tool library (1-99)
let magazineState = [];   // App digital twin pocket configuration (1-21)
let cncPocketState = {};  // Actual machine pocket mapping from ATCTL
let cncToolsState = {};   // Live offsets/life from TOLSM1
let cncGroupsState = {};  // Redundant groups parsed from TOLSM1
let selectedToolNo = null;

// WebSocket setup
function connectWS() {
    ws = new WebSocket(wsUrl);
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
        setTimeout(connectWS, 3000); // Auto reconnect
    };

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        render(data);
    };
}
connectWS();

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

    // Status / Program
    if (data.program_number !== undefined) {
        const progNumInt = Math.round(data.program_number);
        els.progNum.textContent = progNumInt;
        
        const paddedProg = "O" + String(progNumInt).padStart(4, '0');
        els.progFileName.textContent = `Currently Running ${paddedProg}`;
    }
    
    if (data.machine_mode_text !== undefined) els.mode.textContent = data.machine_mode_text;

    // Tools basic
    if (data.tool_current !== undefined) els.toolCur.textContent = "T" + data.tool_current;
    if (data.tool_next !== undefined) els.toolNext.textContent = "T" + data.tool_next;

    // Times
    if (data.power_on_time !== undefined) els.timeOn.textContent = data.power_on_time;
    if (data.operation_time !== undefined) els.timeCutting.textContent = data.operation_time;

    // Sync live tool data from machine if available
    if (data.pocket_state) {
        cncPocketState = data.pocket_state;
    }
    if (data.cnc_tools) {
        cncToolsState = data.cnc_tools;
    }
    if (data.cnc_groups) {
        cncGroupsState = data.cnc_groups;
    }

    if (activeTab === 'tools') {
        renderSpindleTool();
        renderPocketGrid();
        checkSafetyStatus();
    }
}

function formatAxis(val) {
    if (val === undefined || val === null) return "0.000";
    return Number(val).toFixed(3);
}

// Tab switcher
function switchTab(tabId) {
    activeTab = tabId;
    document.querySelectorAll('.tab-content').forEach(el => el.style.display = 'none');
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    
    if (tabId === 'dashboard') {
        document.getElementById('tab-dashboard').style.display = 'block';
        document.getElementById('tab-btn-dashboard').classList.add('active');
    } else if (tabId === 'tools') {
        document.getElementById('tab-tools').style.display = 'block';
        document.getElementById('tab-btn-tools').classList.add('active');
        // Load data on switch
        loadToolLibrary();
    }
}

// Tool Library Logic
async function loadToolLibrary() {
    try {
        await Promise.all([
            fetchTools(),
            fetchMagazine(),
            fetchProfiles(),
            fetchGroups()
        ]);
        renderToolList();
        renderPocketGrid();
        renderSpindleTool();
        checkSafetyStatus();
    } catch (e) {
        console.error("Failed to load tool library data: ", e);
    }
}

async function fetchTools() {
    const res = await fetch('/api/tools');
    masterTools = await res.json();
}

async function fetchMagazine() {
    const res = await fetch('/api/magazine');
    magazineState = await res.json();
}

async function fetchProfiles() {
    const res = await fetch('/api/profiles');
    const profiles = await res.json();
    els.profileSelect.innerHTML = '<option value="">-- Select Profile --</option>';
    profiles.forEach(p => {
        const opt = document.createElement('option');
        opt.value = p.id;
        opt.textContent = p.name;
        els.profileSelect.appendChild(opt);
    });
}

async function fetchGroups() {
    const res = await fetch('/api/groups');
    const groups = await res.json();
    // Merge group info back into master tools list locally
    masterTools.forEach(t => t.group_number = 0);
    for (const [groupNum, toolList] of Object.entries(groups)) {
        toolList.forEach(tNum => {
            const tool = masterTools.find(mt => mt.tool_number === tNum);
            if (tool) tool.group_number = parseInt(groupNum);
        });
    }
}

// Render Spindle Tool
function renderSpindleTool() {
    const spindleToolNo = cncPocketState["spindle"];
    if (spindleToolNo) {
        const tool = masterTools.find(mt => mt.tool_number === spindleToolNo);
        els.spindleToolNum.textContent = `T${spindleToolNo}`;
        els.spindleToolName.textContent = tool ? tool.name : "Unknown CNC Tool";
        els.spindleToolDesc.textContent = tool ? `Dia: ${tool.diameter} | Flutes: ${tool.flutes}` : "No offline description";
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
        // App intended state
        const pocketData = magazineState.find(ms => ms.pocket_number === p);
        const intendedToolNo = pocketData ? pocketData.tool_number : null;
        const tool = intendedToolNo ? masterTools.find(mt => mt.tool_number === intendedToolNo) : null;
        
        // Machine actual state from ATCTL
        const actualToolNo = cncPocketState[p] !== undefined ? cncPocketState[p] : null;
        
        const cell = document.createElement('div');
        cell.className = 'pocket-cell';
        cell.dataset.pocket = p;
        
        // Safety Warning logic
        let hasMismatch = false;
        if (intendedToolNo !== null && actualToolNo !== null && intendedToolNo !== actualToolNo) {
            hasMismatch = true;
            cell.classList.add('mismatch');
        }

        // Tool group styling
        if (tool && tool.group_number > 0) {
            cell.classList.add('group-member');
        }
        
        // Setup Drag & Drop
        cell.setAttribute('draggable', 'false');
        cell.addEventListener('dragover', (e) => e.preventDefault());
        cell.addEventListener('drop', (e) => handleDropOnPocket(e, p));
        
        // Setup Click to Edit
        cell.addEventListener('click', () => {
            if (intendedToolNo) {
                editTool(intendedToolNo);
            }
        });
        
        // Warning Badge
        if (hasMismatch) {
            const warn = document.createElement('div');
            warn.className = 'warning-indicator';
            warn.textContent = '⚠';
            warn.title = `Mismatch! Profile expects T${intendedToolNo}, machine registered T${actualToolNo}`;
            cell.appendChild(warn);
        }

        // Pocket header
        const header = document.createElement('div');
        header.className = 'pocket-number';
        header.textContent = `POCKET ${p}`;
        cell.appendChild(header);

        // Tool ID
        const toolNumDiv = document.createElement('div');
        toolNumDiv.className = 'pocket-tool-val';
        toolNumDiv.textContent = intendedToolNo ? `T${intendedToolNo}` : 'EMPTY';
        cell.appendChild(toolNumDiv);

        // Tool description
        const details = document.createElement('div');
        details.className = 'pocket-details';
        details.textContent = tool ? tool.name : (intendedToolNo ? 'Unknown Tool' : '---');
        cell.appendChild(details);

        // Tool Life Bar
        if (tool && tool.max_life_minutes > 0) {
            const lifePct = Math.min(100, (tool.current_life_minutes / tool.max_life_minutes) * 100);
            const lifeContainer = document.createElement('div');
            lifeContainer.className = 'pocket-life';
            
            const progress = document.createElement('div');
            progress.className = 'pocket-life-bar';
            
            const fill = document.createElement('div');
            fill.className = 'pocket-life-fill';
            fill.style.width = `${lifePct}%`;
            
            if (lifePct >= 100) fill.classList.add('expired');
            else if (lifePct >= 80) fill.classList.add('warning');
            
            progress.appendChild(fill);
            lifeContainer.appendChild(progress);
            cell.appendChild(lifeContainer);
            cell.title = `Life: ${tool.current_life_minutes.toFixed(1)} / ${tool.max_life_minutes} mins (${lifePct.toFixed(0)}%)`;
        }

        // Right-click or middle-click to clear pocket
        cell.addEventListener('contextmenu', (e) => {
            e.preventDefault();
            clearPocket(p);
        });

        els.pocketGrid.appendChild(cell);
    }
}

// Check Safety Status Banner
function checkSafetyStatus() {
    let matches = true;
    let mismatchPockets = [];
    
    for (let p = 1; p <= 21; p++) {
        const pocketData = magazineState.find(ms => ms.pocket_number === p);
        const intended = pocketData ? pocketData.tool_number : null;
        const actual = cncPocketState[p] !== undefined ? cncPocketState[p] : null;
        
        if (intended !== null && actual !== null && intended !== actual) {
            matches = false;
            mismatchPockets.push(p);
        }
    }
    
    if (matches) {
        els.safetyWarningBanner.className = 'safety-banner safe';
        els.safetyBannerIcon.textContent = '✔';
        els.safetyBannerText.textContent = 'Safety Check: Magazine state matches machine registry.';
    } else {
        els.safetyWarningBanner.className = 'safety-banner warn';
        els.safetyBannerIcon.textContent = '⚠';
        els.safetyBannerText.textContent = `Safety Alert: Tool mismatches detected in pocket(s) ${mismatchPockets.join(', ')}!`;
    }
}

// Master Inventory List render
function renderToolList() {
    els.inventoryList.innerHTML = '';
    const q = els.toolSearch.value.toLowerCase();
    
    // Ensure all 1-99 slots are displayable, or filter
    const displayList = masterTools.filter(t => t.name.toLowerCase().includes(q) || String(t.tool_number).includes(q));
    
    displayList.forEach(tool => {
        const item = document.createElement('div');
        item.className = 'inventory-item';
        if (tool.tool_number === selectedToolNo) {
            item.classList.add('selected');
        }
        
        // Draggable
        item.setAttribute('draggable', 'true');
        item.addEventListener('dragstart', (e) => {
            e.dataTransfer.setData('text/plain', tool.tool_number);
        });
        
        item.addEventListener('click', () => {
            editTool(tool.tool_number);
        });
        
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
        
        if (tool.group_number > 0) {
            const badge = document.createElement('span');
            badge.className = 'group-badge';
            badge.textContent = `G${tool.group_number}`;
            right.appendChild(badge);
        }
        
        const dia = document.createElement('span');
        dia.textContent = `${tool.diameter.toFixed(3)} dia`;
        right.appendChild(dia);
        
        item.appendChild(left);
        item.appendChild(right);
        els.inventoryList.appendChild(item);
    });
}

// Edit tool details
function editTool(tNum) {
    const tool = masterTools.find(mt => mt.tool_number === tNum);
    if (!tool) return;
    
    selectedToolNo = tNum;
    els.formTitle.textContent = `EDIT TOOL T${tNum}`;
    els.toolNoInput.value = tool.tool_number;
    els.toolNoInput.disabled = true;
    els.toolNameInput.value = tool.name;
    els.toolDiaInput.value = tool.diameter;
    els.toolFlutesInput.value = tool.flutes;
    els.toolLifeInput.value = tool.max_life_minutes;
    els.toolGroupInput.value = tool.group_number || 0;
    els.toolNotesInput.value = tool.notes || '';
    
    renderToolList();
}

function resetToolForm() {
    selectedToolNo = null;
    els.formTitle.textContent = 'ADD/EDIT TOOL';
    els.toolNoInput.value = '';
    els.toolNoInput.disabled = false;
    els.toolEditorForm.reset();
    renderToolList();
}

async function saveToolForm(event) {
    event.preventDefault();
    const toolNum = parseInt(els.toolNoInput.value);
    const toolData = {
        tool_number: toolNum,
        name: els.toolNameInput.value,
        diameter: parseFloat(els.toolDiaInput.value),
        flutes: parseInt(els.toolFlutesInput.value),
        max_life_minutes: parseFloat(els.toolLifeInput.value),
        notes: els.toolNotesInput.value
    };
    
    // Save master tool definition
    const saveRes = await fetch('/api/tools', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(toolData)
    });
    
    if (saveRes.ok) {
        // Save tool group mapping if specified
        const gNum = parseInt(els.toolGroupInput.value);
        if (gNum >= 0) {
            // First fetch existing group tools, append, then save
            const gRes = await fetch('/api/groups');
            const groups = await gRes.json();
            
            // Remove tool from any previous group first
            for (const [grp, tList] of Object.entries(groups)) {
                if (tList.includes(toolNum)) {
                    const idx = tList.indexOf(toolNum);
                    tList.splice(idx, 1);
                    await fetch(`/api/groups/${grp}`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ tool_numbers: tList })
                    });
                }
            }
            
            if (gNum > 0) {
                const grpTools = groups[gNum] || [];
                if (!grpTools.includes(toolNum)) {
                    grpTools.push(toolNum);
                }
                await fetch(`/api/groups/${gNum}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ tool_numbers: grpTools })
                });
            }
        }
        
        resetToolForm();
        loadToolLibrary();
    }
}

// Drag & drop assignments
async function handleDropOnPocket(e, pocketNum) {
    e.preventDefault();
    const toolNum = parseInt(e.dataTransfer.getData('text/plain'));
    if (!toolNum) return;
    
    await fetch(`/api/magazine/${pocketNum}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tool_number: toolNum })
    });
    
    loadToolLibrary();
}

async function clearPocket(pocketNum) {
    await fetch(`/api/magazine/${pocketNum}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tool_number: null })
    });
    loadToolLibrary();
}

// Profiles logic
async function applyActiveProfile() {
    const profId = els.profileSelect.value;
    if (!profId) return;
    
    const res = await fetch(`/api/profiles/${profId}/apply`, { method: 'POST' });
    if (res.ok) {
        loadToolLibrary();
    }
}

function openSaveProfileModal() {
    document.getElementById('save-profile-modal').style.display = 'flex';
}

function closeSaveProfileModal() {
    document.getElementById('save-profile-modal').style.display = 'none';
}

async function submitSaveProfile() {
    const name = document.getElementById('new-profile-name').value;
    const desc = document.getElementById('new-profile-desc').value;
    if (!name) return;
    
    // Map active magazine mapping to new profile
    const mapping = {};
    magazineState.forEach(m => {
        mapping[m.pocket_number] = m.tool_number;
    });
    
    const res = await fetch('/api/profiles', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            name: name,
            description: desc,
            pocket_mapping: mapping
        })
    });
    
    if (res.ok) {
        closeSaveProfileModal();
        loadToolLibrary();
    }
}

async function deleteActiveProfile() {
    const profId = els.profileSelect.value;
    if (!profId) return;
    
    if (confirm("Are you sure you want to delete this profile?")) {
        const res = await fetch(`/api/profiles/${profId}`, { method: 'DELETE' });
        if (res.ok) {
            loadToolLibrary();
        }
    }
}

async function onProfileSelected() {
    // We can preview it or let them click apply
}
