
"""System resource detection and model resource allocation."""

from dataclasses import dataclass
import ctypes
import logging
import os
import subprocess
import threading
from typing import Callable, Optional


class ResourceManagerError(Exception):
    """Base exception for resource manager errors."""


class ResourceAllocationError(ResourceManagerError):
    """Raised when requested resources cannot be allocated."""


class ResourceReservationError(ResourceManagerError):
    """Raised when a reservation cannot be created or released."""


@dataclass(frozen=True)
class ResourceSnapshot:
    """Represents the currently available system resources."""

    total_ram_bytes: int
    available_ram_bytes: int
    total_vram_bytes: Optional[int] = None
    available_vram_bytes: Optional[int] = None
    gpu_name: Optional[str] = None

    @property
    def used_ram_bytes(self) -> int:
        return max(0, self.total_ram_bytes - self.available_ram_bytes)

    @property
    def used_vram_bytes(self) -> Optional[int]:
        if self.total_vram_bytes is None or self.available_vram_bytes is None:
            return None

        return max(0, self.total_vram_bytes - self.available_vram_bytes)


@dataclass(frozen=True)
class ResourceRequirements:
    """Resources required by a model."""

    ram_bytes: int
    vram_bytes: int = 0

    def __post_init__(self):
        if self.ram_bytes < 0 or self.vram_bytes < 0:
            raise ValueError("Resource requirements cannot be negative.")


@dataclass(frozen=True)
class ResourceReservation:
    """A logical reservation for a model."""

    model_id: str
    requirements: ResourceRequirements


@dataclass(frozen=True)
class AllocationCheck:
    """Result of checking whether resources can be allocated."""

    allowed: bool
    reason: str


class ResourceDetector:
    """Detects system RAM and available NVIDIA GPU resources."""

    @staticmethod
    def detect_ram():
        """Return total and available system RAM in bytes."""

        if os.name == "nt":
            class MemoryStatus(ctypes.Structure):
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

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)

            result = ctypes.windll.kernel32.GlobalMemoryStatusEx(
                ctypes.byref(status)
            )

            if not result:
                raise ResourceManagerError(
                    "Windows could not provide memory information."
                )

            return status.ullTotalPhys, status.ullAvailPhys

        if hasattr(os, "sysconf"):
            try:
                page_size = os.sysconf("SC_PAGE_SIZE")
                total_pages = os.sysconf("SC_PHYS_PAGES")
                available_pages = os.sysconf("SC_AVPHYS_PAGES")

                return (
                    page_size * total_pages,
                    page_size * available_pages,
                )
            except (ValueError, OSError):
                pass

        raise ResourceManagerError(
            "System RAM detection is not supported on this platform."
        )

    @staticmethod
    def detect_nvidia_gpu():
        """
        Return NVIDIA GPU information.

        Returns None when NVIDIA telemetry is unavailable.
        """

        command = [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free",
            "--format=csv,noheader,nounits",
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )

            line = result.stdout.strip().splitlines()[0]
            name, total_mb, free_mb = [
                value.strip() for value in line.split(",", 2)
            ]

            return {
                "name": name,
                "total_vram_bytes": int(total_mb) * 1024 * 1024,
                "available_vram_bytes": int(free_mb) * 1024 * 1024,
            }

        except (
            FileNotFoundError,
            subprocess.SubprocessError,
            IndexError,
            ValueError,
        ):
            return None

    @classmethod
    def detect(cls) -> ResourceSnapshot:
        """Detect available system resources."""

        total_ram, available_ram = cls.detect_ram()
        gpu = cls.detect_nvidia_gpu()

        if gpu is None:
            return ResourceSnapshot(
                total_ram_bytes=total_ram,
                available_ram_bytes=available_ram,
            )

        return ResourceSnapshot(
            total_ram_bytes=total_ram,
            available_ram_bytes=available_ram,
            total_vram_bytes=gpu["total_vram_bytes"],
            available_vram_bytes=gpu["available_vram_bytes"],
            gpu_name=gpu["name"],
        )


class ResourceManager:
    """
    Tracks system resources and manages logical model reservations.

    Reservations represent planned resource allocations. The component
    requesting a reservation is responsible for releasing it when the
    corresponding model is unloaded.
    """

    def __init__(
        self,
        detector: Optional[Callable[[], ResourceSnapshot]] = None,
        ram_safety_margin: float = 0.15,
        vram_safety_margin: float = 0.10,
        logger: Optional[logging.Logger] = None,
    ):
        if not 0 <= ram_safety_margin < 1:
            raise ValueError("RAM safety margin must be between 0 and 1.")

        if not 0 <= vram_safety_margin < 1:
            raise ValueError("VRAM safety margin must be between 0 and 1.")

        self._detector = detector or ResourceDetector.detect
        self._ram_safety_margin = ram_safety_margin
        self._vram_safety_margin = vram_safety_margin
        self._logger = logger or logging.getLogger("aura.resources")

        self._reservations = {}
        self._lock = threading.RLock()

    def get_snapshot(self) -> ResourceSnapshot:
        """Return a fresh resource snapshot."""

        snapshot = self._detector()

        if not isinstance(snapshot, ResourceSnapshot):
            raise ResourceManagerError(
                "Resource detector returned an invalid snapshot."
            )

        return snapshot

    def get_reservations(self):
        """Return a copy of all current reservations."""

        with self._lock:
            return dict(self._reservations)

    def get_reserved_resources(self) -> ResourceRequirements:
        """Calculate the total resources reserved by Aura."""

        with self._lock:
            ram = sum(
                reservation.requirements.ram_bytes
                for reservation in self._reservations.values()
            )

            vram = sum(
                reservation.requirements.vram_bytes
                for reservation in self._reservations.values()
            )

        return ResourceRequirements(
            ram_bytes=ram,
            vram_bytes=vram,
        )

    def check_availability(
        self,
        requirements: ResourceRequirements,
    ) -> AllocationCheck:
        """Check whether the requested resources can be reserved."""

        if not isinstance(requirements, ResourceRequirements):
            raise TypeError("requirements must be ResourceRequirements.")

        with self._lock:
            snapshot = self.get_snapshot()

            reserved_ram = sum(
                item.requirements.ram_bytes
                for item in self._reservations.values()
            )

            reserved_vram = sum(
                item.requirements.vram_bytes
                for item in self._reservations.values()
            )

            usable_ram = int(
                snapshot.available_ram_bytes
                * (1 - self._ram_safety_margin)
            )

            if reserved_ram + requirements.ram_bytes > usable_ram:
                return AllocationCheck(
                    False,
                    "Insufficient available RAM after safety margin.",
                )

            if requirements.vram_bytes > 0:
                if snapshot.available_vram_bytes is None:
                    return AllocationCheck(
                        False,
                        "GPU VRAM availability could not be determined.",
                    )

                usable_vram = int(
                    snapshot.available_vram_bytes
                    * (1 - self._vram_safety_margin)
                )

                if reserved_vram + requirements.vram_bytes > usable_vram:
                    return AllocationCheck(
                        False,
                        "Insufficient available VRAM after safety margin.",
                    )

            return AllocationCheck(True, "Resources are available.")

    def reserve(
        self,
        model_id: str,
        requirements: ResourceRequirements,
    ) -> ResourceReservation:
        """Reserve resources for a model."""

        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("model_id must be a non-empty string.")

        if not isinstance(requirements, ResourceRequirements):
            raise TypeError("requirements must be ResourceRequirements.")

        with self._lock:
            if model_id in self._reservations:
                raise ResourceReservationError(
                    f"Model '{model_id}' already has a reservation."
                )

            check = self.check_availability(requirements)

            if not check.allowed:
                raise ResourceAllocationError(check.reason)

            reservation = ResourceReservation(
                model_id=model_id,
                requirements=requirements,
            )

            self._reservations[model_id] = reservation

            self._logger.info(
                "Reserved resources for model '%s' (RAM: %s bytes, VRAM: %s bytes).",
                model_id,
                requirements.ram_bytes,
                requirements.vram_bytes,
            )

            return reservation

    def release(self, model_id: str) -> ResourceReservation:
        """Release a model's resource reservation."""

        with self._lock:
            if model_id not in self._reservations:
                raise ResourceReservationError(
                    f"Model '{model_id}' has no active reservation."
                )

            reservation = self._reservations.pop(model_id)

            self._logger.info(
                "Released resource reservation for model '%s'.",
                model_id,
            )

            return reservation

    def is_reserved(self, model_id: str) -> bool:
        """Return whether a model currently has a reservation."""

        with self._lock:
            return model_id in self._reservations

    def can_allocate(
        self,
        requirements: ResourceRequirements,
    ) -> bool:
        """Convenience method returning only the allocation result."""

        return self.check_availability(requirements).allowed
