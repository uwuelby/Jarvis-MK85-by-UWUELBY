# WebSocket 1006 Error - Troubleshooting Guide

## Error Description
```
SYS: GenAI APIError: 1006 None. abnormal closure [internal]
```

**What is Error 1006?**
- WebSocket protocol error code for "abnormal closure"
- Connection terminated unexpectedly by the server or network
- NOT a client-side crash — system will automatically reconnect

## ✅ Fixes Applied (2026-06-07)

### 1. **Exponential Backoff**
- Old: Fixed 5-second delay between reconnections
- New: Progressive delays: 5s → 10s → 20s → 30s (max)
- Benefit: Reduces API load if service is temporarily unavailable
- Location: `main.py` lines 3776-3825 (`run()` method)

### 2. **Better Error Logging**
- Improved console output showing:
  - Error type (e.g., `APIError`, `ConnectionError`)
  - Detailed error message
  - Reconnection attempt number
  - Wait time for next attempt
- UI feedback updated with reconnection details

### 3. **WebSocket Error Detection**
- Enhanced `_receive_audio()` method to detect 1006/1008 errors
- Logs more diagnostic info
- Properly triggers reconnection instead of crashing

---

## Common Causes

| Cause | Fix |
|-------|-----|
| **API Server Maintenance** | Automatic reconnection with exponential backoff |
| **Network Timeout** | Check internet connection, try again |
| **Rate Limiting** | Exponential backoff will help; don't restart too quickly |
| **API Key Issues** | Verify in `api_keys.json` or `config/api_keys.json` |
| **Firewall/Proxy** | Check network settings, disable VPN if active |
| **Long Idle Sessions** | System handles gracefully; reconnects automatically |

---

## How to Monitor for Issues

### Check Console Output
```
[JARVIS] [ERR] Connection lost (APIError): 1006 None. abnormal closure
[JARVIS] [RECONNECT] Attempt #1, waiting 5s...
[JARVIS] [RECONNECT] Connection will be re-established...
```

### UI Notifications
- State changes to "THINKING" during reconnection
- Status bar shows: `SYS: WebSocket closed. Reconnect attempt #N in Xs...`

### Log File
Look for patterns of repeated 1006 errors:
- If error repeats every 5-10 minutes: API server issue
- If random: Network connectivity issue
- If on startup: API key or credential problem

---

## Troubleshooting Steps

### Step 1: Verify API Key
```bash
python -c "
import json
with open('api_keys.json') as f:
    data = json.load(f)
    key = data.get('gemini_api_key', 'NOT FOUND')
    print(f'API Key: {key[:20]}...' if len(key) > 20 else f'API Key: {key}')
"
```

### Step 2: Test API Connectivity
```bash
python -c "
from google import genai
import json

with open('api_keys.json') as f:
    key = json.load(f)['gemini_api_key']

client = genai.Client(api_key=key)
try:
    models = client.models.list()
    print('✓ API connection OK')
    for m in models:
        if 'gemini' in m.name.lower() and 'live' in m.name.lower():
            print(f'  - {m.name}')
except Exception as e:
    print(f'✗ API error: {e}')
"
```

### Step 3: Check Network
```bash
# Test DNS resolution
nslookup generativelanguage.googleapis.com

# Test HTTPS connectivity
python -c "import socket; s=socket.socket(); s.connect(('generativelanguage.googleapis.com', 443)); print('✓ Network OK')"
```

### Step 4: Restart with Debug Logging
```bash
# Add temporary debug logging to main.py if needed
# Set environment variable for verbose logs
python main.py  # Will show detailed connection info
```

---

## When to Seek Help

If the error persists and reconnection loop continues:

1. **Collect logs:**
   ```bash
   # Save console output to file
   python main.py > jarvis_debug.log 2>&1
   # Let it run for 5-10 minutes to capture pattern
   ```

2. **Check these files:**
   - `jarvis_debug.log` - Console output
   - `api_keys.json` - Verify credentials
   - System logs for network issues

3. **Share information about:**
   - When error started (after update? after system restart?)
   - Frequency (constantly? intermittently?)
   - Any network changes (VPN? firewall rules?)
   - First 50 lines of debug log

---

## Technical Details

### Why 1006 Instead of Graceful Close?
- Error 1006 = Server hung up without proper close handshake
- Common reasons:
  - Server forcibly reset connection (rate limit, overload)
  - Proxy/firewall terminated idle connection
  - Network packet loss causing timeout
  - Server crash or emergency shutdown

### How System Handles It
1. Exception caught in `_receive_audio()` 
2. Identified as `APIError` with 1006 code
3. Outer `run()` loop exception handler triggered
4. Exponential backoff applied
5. New session connection established
6. All tasks (audio, processing) restart cleanly

### Why Exponential Backoff?
- Prevents hammering API if it's recovering
- Reduces load during service issues
- Better chance of reconnecting successfully
- Follows REST/WebSocket best practices

---

## Configuration Options (if needed)

To adjust reconnection behavior, modify these in `main.py`:

```python
# Line ~3780 - Change max backoff
max_backoff_seconds = 30  # Default: 30s max, adjust if needed

# Line ~3789 - Change initial backoff
backoff_seconds = min(5 * (2 ** (reconnect_attempt - 1)), max_backoff_seconds)
# To use different formula: backoff_seconds = 2 + (2 * reconnect_attempt)
```

---

## Expected Behavior After Fix

✓ System will automatically reconnect with intelligent backoff  
✓ Console will show detailed reconnection progress  
✓ UI will reflect connection status  
✓ No data loss during reconnection  
✓ Pending commands stored and executed after reconnect  

---

**Last Updated:** 2026-06-07  
**Version:** Jarvis MK37 with Exponential Backoff v1.1
