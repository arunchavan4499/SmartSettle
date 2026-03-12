# SmartSettle Integration Guide

## Backend ↔ Frontend Integration

The FastAPI backend and React frontend are fully wired and ready to use.

---

## Quick Start

### 1. Start the Backend (Terminal 1)

```powershell
cd D:\Codebase\SmartSettle
uv run uvicorn backend.main:app --reload --port 8000
```

**Backend URL:** http://localhost:8000  
**API Docs:** http://localhost:8000/docs (Swagger UI)

### 2. Start the Frontend (Terminal 2)

```powershell
cd D:\Codebase\SmartSettle\frontend
npm run dev
```

**Frontend URL:** http://localhost:5173

---

## Features Implemented

### ✅ Frontend Pages

1. **Schedule Page** (`/`)
   - Upload transactions.csv
   - Configure channel outages
   - Configure fee spikes
   - View scheduling results
   - **Download submission.json** (new!)

2. **Verify Page** (`/verify`)
   - Upload transactions.csv + submission.json
   - Validate assignments
   - View verification errors

3. **Channels Page** (`/channels`)
   - View channel configurations
   - Real-time data from API

### ✅ Backend API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | GET | System health check |
| `/api/channels` | GET | Get channel configurations |
| `/api/schedule` | POST | Upload CSV, run scheduler, get results |
| `/api/verify` | POST | Validate submission against transactions |

---

## API Integration Details

### Vite Proxy Configuration

The frontend uses a Vite proxy to forward API requests:

```javascript
// vite.config.js
server: {
  port: 5173,
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
  },
}
```

**Frontend makes requests to:** `/api/schedule`  
**Vite forwards to:** `http://localhost:8000/api/schedule`

### CORS Configuration

The backend allows requests from both Vite dev servers:

```python
# backend/main.py
origins = [
    "http://localhost:3000",  # React default
    "http://localhost:5173",  # Vite default
]
```

---

## How It Works

### Schedule Flow

1. User uploads `transactions.csv` in React UI
2. Frontend calls `POST /api/schedule` with FormData:
   ```javascript
   formData.append("file", csvFile);
   formData.append("options", JSON.stringify({
     outage: { channel_id: "Channel_F", start: 100, end: 200 },
     fee_spike: { channel_id: "Channel_F", multiplier: 2.0 }
   }));
   ```
3. Backend:
   - Saves file to tempfile
   - Parses transactions
   - Runs scheduler with options
   - Computes stats (channel usage, avg delay, etc.)
   - Returns JSON response
4. Frontend displays results and enables **Download submission.json**

### Verify Flow

1. User uploads `transactions.csv` + `submission.json`
2. Frontend calls `POST /api/verify` with both files
3. Backend validates:
   - No duplicate assignments
   - No unknown transaction IDs
   - Valid channel IDs
   - No deadline misses
   - No capacity violations
4. Frontend displays errors (if any) or success message

---

## Testing the Integration

### Option 1: Use the Web UI (Easiest)

1. Start both servers (see Quick Start above)
2. Open http://localhost:5173
3. Navigate to Schedule page
4. Upload `transactions.csv`
5. Click "Run Scheduler"
6. Click "Download submission.json"

### Option 2: Test API Direct (Swagger)

1. Open http://localhost:8000/docs
2. Try `POST /api/schedule`:
   - Upload `transactions.csv`
   - Add options: `{}`
   - Execute

### Option 3: Use Postman

**Schedule Transactions:**
- Method: `POST`
- URL: `http://localhost:8000/api/schedule`
- Body: `form-data`
  - `file`: (File) `transactions.csv`
  - `options`: (Text) `{}`

**Verify Submission:**
- Method: `POST`
- URL: `http://localhost:8000/api/verify`
- Body: `form-data`
  - `transactions`: (File) `transactions.csv`
  - `submission`: (File) `submission.json`

---

## File Structure

```
D:\Codebase\SmartSettle\
├── solver.py                    # Core scheduling algorithm (optimized)
├── transactions.csv             # Sample transaction data
├── submission.json              # Sample submission
│
├── backend/
│   ├── main.py                  # FastAPI application
│   └── schemas.py               # Pydantic models
│
└── frontend/
    ├── src/
    │   ├── api/
    │   │   └── index.js         # API client (fetch calls)
    │   ├── components/
    │   │   ├── FileUpload.jsx
    │   │   ├── AssignmentsTable.jsx
    │   │   ├── StatsPanel.jsx
    │   │   └── Sidebar.jsx
    │   ├── pages/
    │   │   ├── SchedulePage.jsx # Main upload/schedule page
    │   │   ├── VerifyPage.jsx   # Verification page
    │   │   └── ChannelsPage.jsx # Channel info page
    │   ├── App.jsx              # React router
    │   └── main.jsx             # Entry point
    └── vite.config.js           # Vite config with proxy
```

---

## Common Issues & Solutions

### ❌ Backend: "ModuleNotFoundError: No module named 'schemas'"

**Solution:** Use relative import in `main.py`:
```python
from . import schemas  # ✅ Correct
```
Not:
```python
import schemas  # ❌ Won't work with uvicorn backend.main:app
```

### ❌ Frontend: "Failed to connect to backend"

**Checklist:**
1. ✅ Backend running on port 8000? (`uv run uvicorn backend.main:app --reload --port 8000`)
2. ✅ Vite proxy configured? (Check `vite.config.js`)
3. ✅ CORS enabled? (Check `backend/main.py` origins)

### ❌ CORS Error in Browser Console

**Add frontend dev server to CORS origins:**
```python
# backend/main.py
origins = [
    "http://localhost:3000",
    "http://localhost:5173",  # Your Vite server
]
```

### ❌ Download button doesn't work

**Verify API response includes:**
- `result.assignments` (array)
- `result.total_cost` (number)

---

## Next Steps

- ✅ Backend + Frontend fully integrated
- ✅ Download submission.json button added
- ✅ All endpoints working
- ✅ CORS configured
- ✅ File upload working

**Ready for deployment!**

To build for production:
```powershell
cd frontend
npm run build
```

Deploy the `frontend/dist` folder and run the backend with:
```powershell
uv run uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
