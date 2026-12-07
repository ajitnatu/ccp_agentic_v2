"""White-box unit tests for ccp_ecu (spec cases CCP_UT_W01..W14).

Run:  python test/ccp_ut_wb.py
The CAN HAL used by ccp_ecu is replaced by test doubles; each test starts from ccp_init().
"""
import os
import sys
import unittest
from collections import deque
from unittest import mock

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import ccp_ecu  # noqa: E402


def connect_cro(ctr):
    return [0x01, ctr, 0x00, 0x02, 0, 0, 0, 0]


def dto_ack(ctr):
    return [0xFF, 0x00, ctr, 0, 0, 0, 0, 0]


class WhiteBoxBase(unittest.TestCase):
    def setUp(self):
        self.driver = deque()  # frames pending in the fake CAN driver
        self.read = mock.patch.object(ccp_ecu, "hal_can_read", side_effect=self.fake_read)
        self.write = mock.patch.object(ccp_ecu, "hal_can_write", return_value=True)
        self.read_mock = self.read.start()
        self.write_mock = self.write.start()
        self.addCleanup(self.read.stop)
        self.addCleanup(self.write.stop)
        self.assertTrue(ccp_ecu.ccp_init())

    def fake_read(self):
        if self.driver:
            buff, can_id = self.driver.popleft()
            return list(buff), can_id
        return [], 0


class TestInitAndReceive(WhiteBoxBase):
    def test_w01_init_state(self):
        ccp_ecu.ccp_connected = True
        ccp_ecu.ccp_mta[0] = [0, 0x1000]
        ccp_ecu.cro_queue.append(connect_cro(1))
        ccp_ecu.tx_pending = dto_ack(1)
        ccp_ecu.tx_retry_count = 2
        ccp_ecu.ccp_memory[5] = 0x77
        self.assertIs(ccp_ecu.ccp_init(), True)
        self.assertFalse(ccp_ecu.ccp_connected)
        self.assertEqual(ccp_ecu.ccp_mta, [None, None])
        self.assertEqual(ccp_ecu.cro_queue, [])
        self.assertIsNone(ccp_ecu.tx_pending)
        self.assertEqual(ccp_ecu.tx_retry_count, 0)
        self.assertEqual(len(ccp_ecu.ccp_memory), ccp_ecu.CCP_MEM_SIZE)
        self.assertFalse(any(ccp_ecu.ccp_memory))

    def test_w02_receive_no_frame(self):
        self.assertEqual(ccp_ecu.ccp_receive(), 0)
        self.assertEqual(ccp_ecu.cro_queue, [])
        self.assertEqual(self.read_mock.call_count, 1)

    def test_w03_receive_filters_id_and_length(self):
        valid = connect_cro(9)
        self.driver.extend([
            ([0] * 8, 0x211),
            (valid[:7], 0x210),
            (valid, 0x210),
        ])
        self.assertEqual(ccp_ecu.ccp_receive(), 1)
        self.assertEqual(ccp_ecu.cro_queue, [valid])

    def test_w04_receive_respects_queue_capacity(self):
        for ctr in range(20):
            self.driver.append((connect_cro(ctr), 0x210))
        self.assertEqual(ccp_ecu.ccp_receive(), 16)
        self.assertEqual(len(self.driver), 4)
        self.assertTrue(ccp_ecu.ccp_process())
        self.assertEqual(ccp_ecu.ccp_receive(), 1)
        self.assertEqual(len(self.driver), 3)
        for _ in range(40):
            ccp_ecu.ccp_background()
        sent = [call.args[0][2] for call in self.write_mock.call_args_list]
        self.assertEqual(sent, list(range(20)))
        self.assertEqual(len(self.driver), 0)


class TestHelpers(WhiteBoxBase):
    def test_w05_build_crm(self):
        self.assertEqual(ccp_ecu.ccp_build_crm(0x00, 0x5A), [0xFF, 0x00, 0x5A, 0, 0, 0, 0, 0])
        crm = ccp_ecu.ccp_build_crm(0x32, 1, [1, 2, 3, 4, 5])
        self.assertEqual(crm, [0xFF, 0x32, 0x01, 1, 2, 3, 4, 5])
        self.assertEqual(len(crm), 8)

    def test_w06_pack_unpack(self):
        self.assertEqual(ccp_ecu.ccp_pack_u32(0x34002000), [0x34, 0x00, 0x20, 0x00])
        self.assertEqual(ccp_ecu.ccp_pack_u32(0x1_0000_0001), [0, 0, 0, 1])
        self.assertEqual(ccp_ecu.ccp_unpack_u32([0x12, 0x34, 0x56, 0x78]), 0x12345678)


class TestProcessAndTransmit(WhiteBoxBase):
    def test_w07_process_empty_queue(self):
        self.assertFalse(ccp_ecu.ccp_process())
        self.write_mock.assert_not_called()

    def test_w08_dto_written_with_dto_id(self):
        ccp_ecu.cro_queue.append(connect_cro(0x21))
        self.assertTrue(ccp_ecu.ccp_process())
        self.write_mock.assert_called_once_with(dto_ack(0x21), 0x211)

    def test_w09_tx_retry_succeeds_before_limit(self):
        self.write_mock.side_effect = [False, False, True]
        ccp_ecu.tx_pending = dto_ack(1)
        self.assertEqual([ccp_ecu.ccp_send_pending() for _ in range(3)], [False, False, True])
        self.assertEqual(self.write_mock.call_count, 3)
        self.assertIsNone(ccp_ecu.tx_pending)
        self.assertEqual(ccp_ecu.tx_retry_count, 0)

    def test_w10_tx_dropped_after_retry_limit(self):
        self.write_mock.return_value = False
        ccp_ecu.tx_pending = dto_ack(1)
        self.assertEqual([ccp_ecu.ccp_send_pending() for _ in range(3)], [False, False, True])
        self.assertIsNone(ccp_ecu.tx_pending)
        self.assertEqual(self.write_mock.call_count, 3)
        self.write_mock.reset_mock()
        self.write_mock.return_value = True
        ccp_ecu.cro_queue.append(connect_cro(7))
        ccp_ecu.ccp_background()
        self.write_mock.assert_called_once_with(dto_ack(7), 0x211)

    def test_w11_pending_dto_blocks_next_cro(self):
        self.write_mock.side_effect = [False, False, True, True]
        self.driver.extend([(connect_cro(1), 0x210), (connect_cro(2), 0x210)])
        ccp_ecu.ccp_background()
        self.assertEqual(self.write_mock.call_count, 1)
        self.assertEqual(len(ccp_ecu.cro_queue), 1)
        ccp_ecu.ccp_background()
        self.assertEqual(self.write_mock.call_count, 2)
        self.assertEqual(len(ccp_ecu.cro_queue), 1)
        ccp_ecu.ccp_background()
        self.assertEqual(self.write_mock.call_count, 4)
        self.assertEqual(ccp_ecu.cro_queue, [])
        self.assertIsNone(ccp_ecu.tx_pending)
        written = [call.args for call in self.write_mock.call_args_list]
        self.assertEqual(written, [(dto_ack(1), 0x211)] * 3 + [(dto_ack(2), 0x211)])


class TestShortUp(WhiteBoxBase):
    def test_w12_short_up_table_entry_and_no_side_effects(self):
        self.assertIs(ccp_ecu.CCP_COMMAND_TABLE[0x0F], ccp_ecu.ccp_cmd_short_up)
        ccp_ecu.ccp_connected = True
        ccp_ecu.ccp_mta[0] = [0, 0x2000]
        ccp_ecu.ccp_memory[0x2000:0x2004] = bytes([0xD0, 0xD1, 0xD2, 0xD3])

        def snapshot():
            return (ccp_ecu.ccp_connected, [list(m) if m else m for m in ccp_ecu.ccp_mta], bytes(ccp_ecu.ccp_memory))

        before = snapshot()
        self.assertEqual(ccp_ecu.ccp_dispatch([0x0F, 5, 4, 0, 0, 0, 0x20, 0]),
                         [0xFF, 0x00, 0x05, 0xD0, 0xD1, 0xD2, 0xD3, 0x00])
        self.assertEqual(snapshot(), before)
        self.assertEqual(ccp_ecu.ccp_dispatch([0x0F, 6, 6, 0, 0, 0, 0x20, 0]),
                         [0xFF, 0x32, 0x06, 0, 0, 0, 0, 0])
        self.assertEqual(snapshot(), before)


class TestDnload6(WhiteBoxBase):
    def snapshot(self):
        return (ccp_ecu.ccp_connected, [list(m) if m else m for m in ccp_ecu.ccp_mta], bytes(ccp_ecu.ccp_memory))

    def test_w13_dnload_6_table_entry_success_and_no_side_effects_on_error(self):
        self.assertIs(ccp_ecu.CCP_COMMAND_TABLE[0x23], ccp_ecu.ccp_cmd_dnload_6)
        ccp_ecu.ccp_connected = True
        ccp_ecu.ccp_mta[0] = [0, 0x2000]
        ccp_ecu.ccp_mta[1] = [0, 0x3000]
        self.assertEqual(ccp_ecu.ccp_dispatch([0x23, 5, 1, 2, 3, 4, 5, 6]),
                         [0xFF, 0x00, 0x05, 0x00, 0x00, 0x00, 0x20, 0x06])
        self.assertEqual(bytes(ccp_ecu.ccp_memory[0x1FFF:0x2007]), bytes([0, 1, 2, 3, 4, 5, 6, 0]))
        self.assertEqual(ccp_ecu.ccp_mta, [[0, 0x2006], [0, 0x3000]])
        self.assertTrue(ccp_ecu.ccp_connected)
        for mta0, err in (([0, 0x10], 0x33), ([0, 0xFFFB], 0x32)):
            ccp_ecu.ccp_mta[0] = mta0
            before = self.snapshot()
            self.assertEqual(ccp_ecu.ccp_dispatch([0x23, 5, 1, 2, 3, 4, 5, 6]),
                             [0xFF, err, 0x05, 0, 0, 0, 0, 0])
            self.assertEqual(self.snapshot(), before)

    def test_w14_dnload_6_undefined_mta0_or_unsupported_extension(self):
        ccp_ecu.ccp_connected = True
        for mta0 in (None, [1, 0x1000]):
            ccp_ecu.ccp_mta[0] = mta0
            before = self.snapshot()
            self.assertEqual(ccp_ecu.ccp_dispatch([0x23, 7, 1, 2, 3, 4, 5, 6]),
                             [0xFF, 0x32, 0x07, 0, 0, 0, 0, 0])
            self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
