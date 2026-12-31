"""Detección automática de hardware en Windows (RAM total/disponible, CPU y GPU CUDA)
y selección de perfil óptimo de transcripción sin dependencias externas pesadas.
"""

from __future__ import annotations

import ctypes
import os
import platform
from dataclasses import asdict, dataclass
from typing import Any


# Requisitos orientativos de RAM libre (en GB) por modelo en modo int8
MODEL_MIN_RAM_GB: dict[str, float] = {
    "small": 1.8,
    "medium": 3.0,
    "latam-turbo": 3.2,
    "large-v3-turbo": 3.2,
    "large-v3": 5.2,
    "custom": 3.0,
}


@dataclass
class HardwareProfile:
    cpu_name: str
    cpu_threads: int
    total_ram_gb: float
    avail_ram_gb: float
    has_cuda: bool
    cuda_device_count: int
    profile_id: str  # "gpu", "high", "balanced", "light"
    profile_label: str
    recommended_device: str  # "cuda" o "cpu"
    recommended_compute_type: str  # "int8_float16" o "int8"
    recommended_model: str
    recommended_beam_size: int
    recommended_per_turn: bool
    recommended_asr_threads: int
    recommended_diarizer_threads: int
    summary_text: str


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _get_memory_gb() -> tuple[float, float]:
    """Obtiene (RAM total GB, RAM disponible GB) mediante la API nativa de Windows."""
    if os.name == "nt":
        try:
            stat = _MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                gb = 1024 ** 3
                return round(stat.ullTotalPhys / gb, 1), round(stat.ullAvailPhys / gb, 1)
        except Exception:
            pass
    return 8.0, 4.0


def _get_cpu_name() -> str:
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if name:
                    return str(name).strip()
        except Exception:
            pass
    return platform.processor() or "Procesador x64"


def _detect_cuda() -> tuple[bool, int]:
    """Comprueba si ctranslate2 detecta GPU NVIDIA CUDA utilizable."""
    try:
        import ctranslate2

        count = int(ctranslate2.get_cuda_device_count())
        if count > 0:
            # Verificar también si los runtimes CUDA básicos están presentes en el sistema
            for dll in ("cublas64_12.dll", "cublas64_11.dll", "cudart64_12.dll", "cudart64_110.dll"):
                try:
                    ctypes.WinDLL(dll)
                    return True, count
                except OSError:
                    continue
    except Exception:
        pass
    return False, 0


def detect_hardware_profile() -> HardwareProfile:
    """Inspecciona el equipo actual y calcula el perfil recomendado de ejecución."""
    cpu_name = _get_cpu_name()
    cores = max(1, os.cpu_count() or 4)
    total_ram, avail_ram = _get_memory_gb()
    has_cuda, cuda_count = _detect_cuda()

    if has_cuda:
        profile_id = "gpu"
        profile_label = "GPU NVIDIA (CUDA)"
        device = "cuda"
        compute_type = "int8_float16"
        rec_model = "latam-turbo"
        rec_beam = 5
        rec_per_turn = True
        asr_threads = max(2, min(8, cores))
        diar_threads = max(2, min(6, cores))
    elif total_ram >= 15.0 and cores >= 4:
        profile_id = "high"
        profile_label = "Alto (CPU)"
        device = "cpu"
        compute_type = "int8"
        rec_model = "latam-turbo"
        rec_beam = 5
        rec_per_turn = True
        asr_threads = max(2, min(8, cores))
        diar_threads = max(2, min(6, cores))
    elif total_ram >= 7.5 and cores >= 4:
        profile_id = "balanced"
        profile_label = "Equilibrado (CPU)"
        device = "cpu"
        compute_type = "int8"
        rec_model = "latam-turbo" if avail_ram >= 3.5 else "medium"
        rec_beam = 4
        rec_per_turn = True
        asr_threads = max(2, min(6, cores))
        diar_threads = max(2, min(4, cores))
    else:
        profile_id = "light"
        profile_label = "Liviano (CPU)"
        device = "cpu"
        compute_type = "int8"
        rec_model = "small" if total_ram < 7.0 else "medium"
        rec_beam = 3
        rec_per_turn = False
        asr_threads = max(2, min(4, cores))
        diar_threads = 2

    gpu_tag = f" · {cuda_count} GPU CUDA" if has_cuda else " · Solo CPU"
    summary = f"Perfil {profile_label} · {total_ram:.0f} GB RAM ({avail_ram:.1f} GB libres) · {cores} hilos{gpu_tag}"

    return HardwareProfile(
        cpu_name=cpu_name,
        cpu_threads=cores,
        total_ram_gb=total_ram,
        avail_ram_gb=avail_ram,
        has_cuda=has_cuda,
        cuda_device_count=cuda_count,
        profile_id=profile_id,
        profile_label=profile_label,
        recommended_device=device,
        recommended_compute_type=compute_type,
        recommended_model=rec_model,
        recommended_beam_size=rec_beam,
        recommended_per_turn=rec_per_turn,
        recommended_asr_threads=asr_threads,
        recommended_diarizer_threads=diar_threads,
        summary_text=summary,
    )


def get_model_ram_warning(model_key: str, hw: HardwareProfile | None = None) -> str | None:
    """Devuelve una advertencia amigable si el modelo elegido exige más RAM que la disponible."""
    profile = hw or detect_hardware_profile()
    needed = MODEL_MIN_RAM_GB.get(model_key, 3.0)
    if profile.total_ram_gb < needed + 2.0:
        return (
            f"Este equipo tiene {profile.total_ram_gb:.1f} GB de RAM total y el modelo '{model_key}' "
            f"suele necesitar ~{needed:.1f} GB libres. Puede funcionar lento; se recomienda '{profile.recommended_model}'."
        )
    if profile.avail_ram_gb < needed:
        return (
            f"Tienes solo {profile.avail_ram_gb:.1f} GB de RAM libre ahora mismo (el modelo '{model_key}' "
            f"requiere aprox. {needed:.1f} GB). Cierra otras apps o usa '{profile.recommended_model}'."
        )
    return None


def hardware_to_dict(hw: HardwareProfile) -> dict[str, Any]:
    data = asdict(hw)
    data["model_min_ram_gb"] = MODEL_MIN_RAM_GB
    return data
