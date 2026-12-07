import unittest

from tests._modules import load_module

naming = load_module("naming")


class ShortVendorTest(unittest.TestCase):
    def test_strips_corporate_noise(self):
        cases = {
            "Beijing Xiaomi Mobile Software Co., Ltd": "Xiaomi",
            "Xiaomi Electronics Co": "Xiaomi",
            "Beijing Roborock Technology Co., Ltd.": "Roborock",
            "Samsung Electronics Co.,Ltd": "Samsung",
            "Intel Corporate": "Intel",
            "Raspberry Pi Trading Ltd": "Raspberry Pi",
            "Tuya Smart Inc.": "Tuya Smart",
            "Arcadyan Corporation": "Arcadyan",
            "Apple, Inc.": "Apple",
        }
        for vendor, expected in cases.items():
            with self.subTest(vendor=vendor):
                self.assertEqual(naming.short_vendor(vendor), expected)

    def test_empty(self):
        self.assertIsNone(naming.short_vendor(None))
        self.assertIsNone(naming.short_vendor("Co., Ltd."))


class DeviceNameTest(unittest.TestCase):
    def test_hostname_wins(self):
        self.assertEqual(naming.device_name("7c:49:eb:89:36:03", "vacuum", "Xiaomi"), "vacuum")

    def test_vendor_and_suffix(self):
        self.assertEqual(
            naming.device_name("7c:49:eb:89:36:03", None, "Xiaomi Electronics Co"),
            "Xiaomi 89:36:03",
        )

    def test_private_mac(self):
        self.assertTrue(naming.is_private_mac("42:25:ee:3e:f9:2d"))
        self.assertFalse(naming.is_private_mac("7c:49:eb:89:36:03"))
        self.assertEqual(naming.device_name("f6:87:f2:cf:22:ef", None, None), "Private cf:22:ef")

    def test_unknown_vendor_falls_back_to_mac(self):
        self.assertEqual(naming.device_name("00:11:22:33:44:55", None, None), "00:11:22:33:44:55")
