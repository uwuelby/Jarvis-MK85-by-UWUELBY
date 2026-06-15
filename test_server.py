#!/usr/bin/env python3
"""Simple test to verify auto-host server works"""

import asyncio
import sys
sys.path.insert(0, 'integration')

from host_manager import auto_host

async def main():
    print("[TEST] Initializing auto-host...", flush=True)
    try:
        result = await auto_host.initialize()
        print(f"[TEST] Initialize returned: {result}", flush=True)
        if result:
            print("[TEST] ✅ Initialized successfully", flush=True)
            print(f"[TEST] Local IP: {auto_host.local_ip}", flush=True)
            print(f"[TEST] Token: {auto_host.access_token}", flush=True)
            print("[TEST] Starting server...", flush=True)
            await auto_host.start_server()
        else:
            print("[TEST] ❌ Initialization failed", flush=True)
    except Exception as e:
        print(f"[TEST] Exception during initialize: {e}", flush=True)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[TEST] Shutdown complete")
    except Exception as e:
        print(f"[TEST] ERROR: {e}")
        import traceback
        traceback.print_exc()
