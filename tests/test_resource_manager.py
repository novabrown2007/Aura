
"""Tests for Aura's resource manager."""

import unittest

from aura.services.resource_manager import (
    AllocationCheck,
    ResourceAllocationError,
    ResourceManager,
    ResourceManagerError,
    ResourceRequirements,
    ResourceReservationError,
    ResourceSnapshot,
)


class TestResourceManager(unittest.TestCase):

    def setUp(self):
        self.snapshot = ResourceSnapshot(
            total_ram_bytes=32 * 1024**3,
            available_ram_bytes=16 * 1024**3,
            total_vram_bytes=4 * 1024**3,
            available_vram_bytes=3 * 1024**3,
            gpu_name="Test GPU",
        )

        self.manager = ResourceManager(
            detector=lambda: self.snapshot,
            ram_safety_margin=0,
            vram_safety_margin=0,
        )

    def test_get_snapshot(self):
        result = self.manager.get_snapshot()

        self.assertEqual(result.total_ram_bytes, 32 * 1024**3)
        self.assertEqual(result.available_ram_bytes, 16 * 1024**3)
        self.assertEqual(result.gpu_name, "Test GPU")

    def test_snapshot_calculates_used_ram(self):
        self.assertEqual(
            self.snapshot.used_ram_bytes,
            16 * 1024**3,
        )

    def test_snapshot_calculates_used_vram(self):
        self.assertEqual(
            self.snapshot.used_vram_bytes,
            1 * 1024**3,
        )

    def test_snapshot_without_gpu(self):
        snapshot = ResourceSnapshot(
            total_ram_bytes=16 * 1024**3,
            available_ram_bytes=8 * 1024**3,
        )

        self.assertIsNone(snapshot.total_vram_bytes)
        self.assertIsNone(snapshot.available_vram_bytes)
        self.assertIsNone(snapshot.used_vram_bytes)

    def test_negative_requirements_are_rejected(self):
        with self.assertRaises(ValueError):
            ResourceRequirements(ram_bytes=-1)

        with self.assertRaises(ValueError):
            ResourceRequirements(ram_bytes=0, vram_bytes=-1)

    def test_invalid_safety_margin_is_rejected(self):
        with self.assertRaises(ValueError):
            ResourceManager(
                detector=lambda: self.snapshot,
                ram_safety_margin=1,
            )

        with self.assertRaises(ValueError):
            ResourceManager(
                detector=lambda: self.snapshot,
                vram_safety_margin=-0.1,
            )

    def test_resources_are_available(self):
        result = self.manager.check_availability(
            ResourceRequirements(
                ram_bytes=4 * 1024**3,
                vram_bytes=1 * 1024**3,
            )
        )

        self.assertTrue(result.allowed)

    def test_insufficient_ram_is_rejected(self):
        result = self.manager.check_availability(
            ResourceRequirements(
                ram_bytes=20 * 1024**3,
            )
        )

        self.assertFalse(result.allowed)
        self.assertIn("RAM", result.reason)

    def test_insufficient_vram_is_rejected(self):
        result = self.manager.check_availability(
            ResourceRequirements(
                ram_bytes=1 * 1024**3,
                vram_bytes=4 * 1024**3,
            )
        )

        self.assertFalse(result.allowed)
        self.assertIn("VRAM", result.reason)

    def test_vram_requirement_without_gpu_is_rejected(self):
        manager = ResourceManager(
            detector=lambda: ResourceSnapshot(
                total_ram_bytes=16 * 1024**3,
                available_ram_bytes=8 * 1024**3,
            )
        )

        result = manager.check_availability(
            ResourceRequirements(
                ram_bytes=1 * 1024**3,
                vram_bytes=1 * 1024**3,
            )
        )

        self.assertFalse(result.allowed)
        self.assertIn("VRAM", result.reason)

    def test_ram_safety_margin_is_enforced(self):
        manager = ResourceManager(
            detector=lambda: self.snapshot,
            ram_safety_margin=0.5,
        )

        result = manager.check_availability(
            ResourceRequirements(ram_bytes=9 * 1024**3)
        )

        self.assertFalse(result.allowed)

    def test_vram_safety_margin_is_enforced(self):
        manager = ResourceManager(
            detector=lambda: self.snapshot,
            vram_safety_margin=0.5,
        )

        result = manager.check_availability(
            ResourceRequirements(
                ram_bytes=1,
                vram_bytes=2 * 1024**3,
            )
        )

        self.assertFalse(result.allowed)

    def test_reserve_resources(self):
        reservation = self.manager.reserve(
            "general",
            ResourceRequirements(
                ram_bytes=4 * 1024**3,
                vram_bytes=2 * 1024**3,
            ),
        )

        self.assertEqual(reservation.model_id, "general")
        self.assertTrue(self.manager.is_reserved("general"))

    def test_duplicate_reservation_is_rejected(self):
        requirements = ResourceRequirements(ram_bytes=1024)

        self.manager.reserve("general", requirements)

        with self.assertRaises(ResourceReservationError):
            self.manager.reserve("general", requirements)

    def test_reservation_prevents_overallocation(self):
        self.manager.reserve(
            "first",
            ResourceRequirements(ram_bytes=12 * 1024**3),
        )

        result = self.manager.check_availability(
            ResourceRequirements(ram_bytes=5 * 1024**3)
        )

        self.assertFalse(result.allowed)

    def test_vram_reservations_prevent_overallocation(self):
        self.manager.reserve(
            "first",
            ResourceRequirements(
                ram_bytes=1024,
                vram_bytes=2 * 1024**3,
            ),
        )

        result = self.manager.check_availability(
            ResourceRequirements(
                ram_bytes=1024,
                vram_bytes=2 * 1024**3,
            )
        )

        self.assertFalse(result.allowed)

    def test_reservation_rejects_insufficient_resources(self):
        with self.assertRaises(ResourceAllocationError):
            self.manager.reserve(
                "large-model",
                ResourceRequirements(ram_bytes=20 * 1024**3),
            )

    def test_release_reservation(self):
        self.manager.reserve(
            "general",
            ResourceRequirements(ram_bytes=1024),
        )

        reservation = self.manager.release("general")

        self.assertEqual(reservation.model_id, "general")
        self.assertFalse(self.manager.is_reserved("general"))

    def test_release_unknown_reservation_is_rejected(self):
        with self.assertRaises(ResourceReservationError):
            self.manager.release("unknown")

    def test_reserved_resources_are_calculated(self):
        self.manager.reserve(
            "first",
            ResourceRequirements(
                ram_bytes=1024,
                vram_bytes=2048,
            ),
        )

        self.manager.reserve(
            "second",
            ResourceRequirements(
                ram_bytes=4096,
                vram_bytes=8192,
            ),
        )

        reserved = self.manager.get_reserved_resources()

        self.assertEqual(reserved.ram_bytes, 5120)
        self.assertEqual(reserved.vram_bytes, 10240)

    def test_get_reservations_returns_copy(self):
        self.manager.reserve(
            "general",
            ResourceRequirements(ram_bytes=1024),
        )

        reservations = self.manager.get_reservations()
        reservations.clear()

        self.assertTrue(self.manager.is_reserved("general"))

    def test_is_reserved(self):
        self.assertFalse(self.manager.is_reserved("general"))

        self.manager.reserve(
            "general",
            ResourceRequirements(ram_bytes=1024),
        )

        self.assertTrue(self.manager.is_reserved("general"))

    def test_can_allocate(self):
        self.assertTrue(
            self.manager.can_allocate(
                ResourceRequirements(ram_bytes=1024)
            )
        )

    def test_invalid_requirements_type_is_rejected(self):
        with self.assertRaises(TypeError):
            self.manager.check_availability("invalid")

    def test_empty_model_id_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.reserve(
                " ",
                ResourceRequirements(ram_bytes=1024),
            )

    def test_detector_returning_invalid_snapshot_is_rejected(self):
        manager = ResourceManager(detector=lambda: None)

        with self.assertRaises(ResourceManagerError):
            manager.get_snapshot()


if __name__ == "__main__":
    unittest.main()
