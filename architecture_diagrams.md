# Speedio Monitor Flow Diagrams

This document contains flow diagrams for both the backend service and the frontend web dashboard, illustrating how data is retrieved from the Brother Speedio S500 X2 controller and displayed to the user.

---

## 1. Backend Architecture Flow

The Python backend manages the asynchronous polling loop to the machine and serves data to the frontend via WebSockets.

```mermaid
graph TD
    subgraph FastAPI Startup
        A[lifespan startup] -->|Create Task| B[data_polling_loop]
        A -->|Mount| C[Static Files /static]
    end

    subgraph Polling Loop (asyncio)
        B --> D{TCP Connected?}
        D -->|No| E[Connect to IP:10000]
        E -->|Success| F[Set nc_connected = True]
        E -->|Failure| G[Log Error & Wait 5s]
        G --> B

        D -->|Yes| H[Iterate Signals to Poll]
        H --> I[Build PLCD Command]
        I --> J[Calculate Modulo 16 Checksum]
        J --> K[Send to Machine Port 10000]
        K --> L[Read ASCII Response]
        L --> M[Parse, Scale 0.0001, & Clamp RPM]
        M --> N[Update machine.state]
        N --> O[Sleep 100ms]
        O --> B
    end

    subgraph WebSocket Endpoint (/ws)
        P[Browser Client Connects] --> Q{Machine Connected?}
        Q -->|Yes| R[Fetch machine.get_latest_state]
        Q -->|No| S[Prepare Disconnected state + error]
        R --> T[Send JSON to client]
        S --> T
        T --> U[Sleep 100ms]
        U --> Q
    end
```

---

## 2. Frontend Flow (app.js)

The frontend runs in the browser, opening a WebSocket channel to receive data and update the DOM elements.

```mermaid
graph TD
    A[Page Loads] --> B[Connect WebSocket to /ws]
    
    B -->|onopen| C[Update Status Badge to Connected]
    B -->|onclose| D[Update Status Badge to Disconnected]
    
    B -->|onmessage| E[Receive & Parse JSON Data]
    
    E --> F[render data]
    
    subgraph UI Render
        F --> G[Format & Update Axis Positions X, Y, Z, A]
        F --> H[Update Spindle RPM]
        F --> I[Update Spindle Load Bar & Percentage]
        F --> J[Update Program Number & Mode]
        F --> K[Update Tool info T_current & T_next]
    end
    
    I --> L{Load > 90%?}
    L -->|Yes| M[Set Load Bar Color to Red]
    L -->|No| N[Set Load Bar Color to Accent Blue]
```
