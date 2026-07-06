import asyncio
import io
import json
import time
import zipfile
from eudata.api import _unzip_json

def create_fake_zip(size_mb=10):
    data = {"key": "x" * (size_mb * 1024 * 1024)}
    json_data = json.dumps(data).encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data.json", json_data)
    return buf.getvalue()

async def block_test_sync(raw):
    # This runs it synchronously and blocks the loop
    start = time.perf_counter()
    _unzip_json(raw, "test.json")
    return time.perf_counter() - start

async def block_test_async(raw):
    # This runs it in a thread
    start = time.perf_counter()
    await asyncio.to_thread(_unzip_json, raw, "test.json")
    return time.perf_counter() - start

async def ping():
    start = time.perf_counter()
    await asyncio.sleep(0.01)
    return time.perf_counter() - start

async def run_benchmark():
    raw = create_fake_zip(30) # 30MB json string
    print(f"Created fake zip of size {len(raw)} bytes")

    # Test sync
    task1 = asyncio.create_task(ping())
    task2 = asyncio.create_task(block_test_sync(raw))
    ping_time = await task1
    sync_time = await task2
    print(f"Sync:  _unzip_json took {sync_time:.4f}s. Ping task delayed by: {ping_time - 0.01:.4f}s")

    # Test async
    task1 = asyncio.create_task(ping())
    task2 = asyncio.create_task(block_test_async(raw))
    ping_time = await task1
    async_time = await task2
    print(f"Async: _unzip_json took {async_time:.4f}s. Ping task delayed by: {ping_time - 0.01:.4f}s")

if __name__ == "__main__":
    asyncio.run(run_benchmark())
