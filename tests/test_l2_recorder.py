import gzip
import io

from lab.data import l2_recorder as rec


def unmasked(opcode, payload, fin=True):
    n = len(payload)
    head = bytes([(0x80 if fin else 0) | opcode])
    head += bytes([n]) if n < 126 else bytes([126]) + n.to_bytes(2, "big")
    return head + payload


def reader(data):
    f = io.BytesIO(data)
    return lambda n: f.read(n)


def test_client_frame_is_masked_and_decodes_back():
    payload = b"x" * 300                             # 16-bit length path
    frame = rec.encode_frame(rec.OP_PONG, payload, mask=b"\x01\x02\x03\x04")
    assert frame[0] == 0x80 | rec.OP_PONG and frame[1] == 0x80 | 126
    assert rec.read_frame(reader(frame)) == (rec.OP_PONG, payload)


def test_server_frames_with_continuation_and_control():
    data = unmasked(rec.OP_TEXT, b'{"a":', fin=False) + unmasked(0, b"1}") + unmasked(rec.OP_PING, b"hi")
    r = reader(data)
    assert rec.read_frame(r) == (rec.OP_TEXT, b'{"a":1}')
    assert rec.read_frame(r) == (rec.OP_PING, b"hi")


def test_sequence_gap_uses_previous_final_update_id():
    assert not rec.sequence_gap(None, {"pu": 5})
    assert not rec.sequence_gap(10, {"pu": 10})
    assert rec.sequence_gap(10, {"pu": 11})


def test_hourly_file_path_is_utc_and_appending_keeps_gzip_valid(tmp_path):
    p = rec.hour_path(tmp_path, "BTCUSDT", 1_796_633_493_599)      # 2026-12-07 08:51:33 UTC
    assert p.parts[-3:] == ("BTCUSDT", "2026-12-07", "08.jsonl.gz")
    p.parent.mkdir(parents=True)
    for line in (b"1\ta\n", b"2\tb\n"):
        with gzip.open(p, "ab") as f:
            f.write(line)
    assert gzip.open(p).read() == b"1\ta\n2\tb\n"


def test_only_one_instance_holds_the_lock():
    first = rec.single_instance(port=47392)
    assert first is not None and rec.single_instance(port=47392) is None
    first.close()
    again = rec.single_instance(port=47392)
    assert again is not None
    again.close()
