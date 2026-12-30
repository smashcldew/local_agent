# adapters/capacity.py
"""
量出這台電腦能給模型多大的上下文，並只使用其中的 90%。

做法：用兩種大小各載入一次模型，從 Ollama 回報的記憶體用量推算每個 token 要多少記憶體。
結果存在 ~/.maverick/capacity.json，換模型或顯示卡才會重新量。
想自己指定大小，可設定環境變數 MAVERICK_NUM_CTX。
"""
import ctypes
import json
import os
import subprocess
import requests
from constants import get_maverick_home

SAFE_RATIO = 0.9
MIN_CTX = 8192
PROBE_CTX = 32768
# 模型塞不進顯示卡時會用到一般記憶體，速度較慢，所以不再往上加
SHARED_MAX_CTX = 32768
SYSTEM_RESERVE = 4 * 1024 ** 3


def gpu_memory() -> int:
    """NVIDIA 顯示卡的總記憶體（bytes），偵測不到就回傳 0。"""
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10, check=True,
        ).stdout
        return sum(int(line) for line in output.split()) * 1024 ** 2
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def system_memory() -> int:
    """一般記憶體總量（bytes）。"""
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total", "free", "page_total", "page_free", "virtual_total", "virtual_free", "extended")
        ]

    status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.total


def _round_down(tokens: float) -> int:
    return int(tokens) // 1024 * 1024


def _load(host: str, model: str, num_ctx: int) -> tuple:
    """以指定大小載入模型，回傳 (總用量, 顯示卡用量)。"""
    requests.post(
        f"{host}/api/generate", json={"model": model, "options": {"num_ctx": num_ctx}}, timeout=600
    ).raise_for_status()
    response = requests.get(f"{host}/api/ps", timeout=10)
    response.raise_for_status()
    for item in response.json()["models"]:
        if item["name"] == model:
            return item["size"], item["size_vram"]
    raise RuntimeError(f"Ollama 沒有載入 {model}")


def _measure(host: str, model: str, model_max: int, gpu: int, ram: int) -> int:
    probe = min(PROBE_CTX, model_max)
    if probe <= MIN_CTX:
        return probe
    small, _ = _load(host, model, MIN_CTX)
    large, _ = _load(host, model, probe)
    per_token = max((large - small) / (probe - MIN_CTX), 1)
    base = small - per_token * MIN_CTX

    # 先試著全部放進顯示卡。其他程式也會佔用，所以要實際載入確認，放不下就減半
    num_ctx = min(_round_down((gpu * SAFE_RATIO - base) / per_token), model_max)
    while num_ctx >= MIN_CTX:
        total, on_gpu = _load(host, model, num_ctx)
        if on_gpu >= total:
            return num_ctx
        num_ctx = _round_down(num_ctx / 2)

    # 放不下，改用顯示卡加上一般記憶體
    budget = (gpu + ram) * SAFE_RATIO - SYSTEM_RESERVE
    num_ctx = min(_round_down((budget - base) / per_token), model_max, SHARED_MAX_CTX)
    return max(num_ctx, MIN_CTX)


def detect_num_ctx(host: str, model: str) -> int:
    """回傳建議的上下文大小；量不到時退回 8192。"""
    override = os.getenv("MAVERICK_NUM_CTX", "")
    if override.isdigit() and int(override) > 0:
        return int(override)

    try:
        response = requests.post(f"{host}/api/show", json={"model": model}, timeout=10)
        response.raise_for_status()
        info = response.json()["model_info"]
        model_max = next(value for key, value in info.items() if key.endswith(".context_length"))

        gpu, ram = gpu_memory(), system_memory()
        path = os.path.join(str(get_maverick_home()), "capacity.json")
        saved = {}
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                saved = json.load(f)
        key = f"{model}|{gpu}|{ram}"
        if key not in saved:
            print(f"[系統] 第一次使用 {model}，正在測量這台電腦能用多大的上下文，約需一兩分鐘...")
            saved[key] = _measure(host, model, model_max, gpu, ram)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(saved, f, ensure_ascii=False, indent=2)
        return saved[key]
    except Exception as e:
        print(f"[警告] 無法測量上下文大小，先使用 {MIN_CTX}：{e}")
        return MIN_CTX
