import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'integration'))

from main import JarvisMasterIntegration

async def main():
    print('BEFORE INIT', flush=True)
    master = JarvisMasterIntegration()
    result = await master.initialize()
    print('AFTER INIT', result, flush=True)

if __name__ == '__main__':
    asyncio.run(main())
