"""SFS2X Binary Decoder with TCP stream reassembly. Per-instance buffer."""
import struct
import zlib
from typing import Optional, Tuple
from .types import SFSDataType, SFSObject, SFSArray


class SFSError(Exception):
    pass


class SFSDecoder:
    def __init__(self):
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list:
        self._buffer.extend(data)
        packets = []
        while len(self._buffer) >= 4:
            if self._buffer[0] != 0x80:
                idx = self._buffer.find(b'\x80')
                if idx == -1:
                    self._buffer.clear()
                    break
                self._buffer = self._buffer[idx:]
                continue
            if len(self._buffer) < 4:
                break
            packet_len = struct.unpack('>H', self._buffer[1:3])[0]
            if packet_len == 0:
                self._buffer = self._buffer[4:]
                continue
            total = 3 + packet_len
            if len(self._buffer) < total:
                break
            raw = bytes(self._buffer[3:total])
            self._buffer = self._buffer[total:]
            msg = self._parse_packet(raw)
            if msg:
                packets.append(msg)
        return packets

    def _parse_packet(self, raw: bytes):
        try:
            offset = 0
            if len(raw) < 2:
                return None
            compressed = raw[offset]
            offset += 1
            if compressed == 1:
                dsize = struct.unpack('>I', raw[offset:offset + 4])[0]
                offset += 4
                payload = zlib.decompress(raw[offset:])
            else:
                payload = raw[offset:]
            if not payload:
                return None
            controller_id = payload[0]
            offset = 1
            if offset >= len(payload):
                return None
            action_id = payload[offset]
            offset += 1
            params = None
            if offset < len(payload) and payload[offset] == SFSDataType.SFS_OBJECT:
                offset += 1
                params, offset = self._decode_object(payload, offset)
            return {'controller_id': controller_id, 'action_id': action_id, 'params': params}
        except Exception as e:
            raise SFSError(f"Packet parse failed: {e}")

    def _decode_object(self, data, offset):
        obj = SFSObject()
        if offset >= len(data):
            raise SFSError("EOF reading key count")
        key_count = data[offset]
        offset += 1
        for _ in range(key_count):
            if offset >= len(data):
                raise SFSError("EOF reading key length")
            key_len = data[offset]
            offset += 1
            if offset + key_len > len(data):
                raise SFSError("Key extends beyond data")
            key = data[offset:offset + key_len].decode('utf-8', errors='replace')
            offset += key_len
            if offset >= len(data):
                raise SFSError("EOF reading type")
            type_code = data[offset]
            offset += 1
            value, offset = self._decode_value(data, offset, type_code)
            obj._data[key] = value
            obj._types[key] = SFSDataType(type_code)
        return obj, offset

    def _decode_array(self, data, offset):
        arr = SFSArray()
        if offset + 2 > len(data):
            raise SFSError("EOF reading array count")
        count = struct.unpack('>H', data[offset:offset + 2])[0]
        offset += 2
        for _ in range(count):
            if offset >= len(data):
                raise SFSError("EOF reading array element type")
            type_code = data[offset]
            offset += 1
            value, offset = self._decode_value(data, offset, type_code)
            arr._data.append(value)
            arr._types.append(SFSDataType(type_code))
        return arr, offset

    def _decode_value(self, data, offset, type_code):
        t = SFSDataType(type_code)
        if t == SFSDataType.NULL:
            return None, offset
        elif t == SFSDataType.BOOL:
            return data[offset] == 1, offset + 1
        elif t == SFSDataType.BYTE:
            return struct.unpack('>b', data[offset:offset + 1])[0], offset + 1
        elif t == SFSDataType.SHORT:
            return struct.unpack('>h', data[offset:offset + 2])[0], offset + 2
        elif t == SFSDataType.INT:
            return struct.unpack('>i', data[offset:offset + 4])[0], offset + 4
        elif t == SFSDataType.LONG:
            return struct.unpack('>q', data[offset:offset + 8])[0], offset + 8
        elif t == SFSDataType.FLOAT:
            return struct.unpack('>f', data[offset:offset + 4])[0], offset + 4
        elif t == SFSDataType.DOUBLE:
            return struct.unpack('>d', data[offset:offset + 8])[0], offset + 8
        elif t == SFSDataType.UTF_STRING:
            sl = struct.unpack('>H', data[offset:offset + 2])[0]
            offset += 2
            if offset + sl > len(data):
                raise SFSError("String extends beyond data")
            return data[offset:offset + sl].decode('utf-8', errors='replace'), offset + sl
        elif t == SFSDataType.BOOL_ARRAY:
            c, offset = self._varint(data, offset)
            return [data[offset + i] == 1 for i in range(c)], offset + c
        elif t == SFSDataType.BYTE_ARRAY:
            c, offset = self._varint(data, offset)
            return bytes(data[offset:offset + c]), offset + c
        elif t == SFSDataType.SHORT_ARRAY:
            c, offset = self._varint(data, offset)
            return list(struct.unpack(f'>{c}h', data[offset:offset + c * 2])), offset + c * 2
        elif t == SFSDataType.INT_ARRAY:
            c, offset = self._varint(data, offset)
            return list(struct.unpack(f'>{c}i', data[offset:offset + c * 4])), offset + c * 4
        elif t == SFSDataType.LONG_ARRAY:
            c, offset = self._varint(data, offset)
            return list(struct.unpack(f'>{c}q', data[offset:offset + c * 8])), offset + c * 8
        elif t == SFSDataType.FLOAT_ARRAY:
            c, offset = self._varint(data, offset)
            return list(struct.unpack(f'>{c}f', data[offset:offset + c * 4])), offset + c * 4
        elif t == SFSDataType.DOUBLE_ARRAY:
            c, offset = self._varint(data, offset)
            return list(struct.unpack(f'>{c}d', data[offset:offset + c * 8])), offset + c * 8
        elif t == SFSDataType.UTF_STRING_ARRAY:
            c, offset = self._varint(data, offset)
            vals = []
            for _ in range(c):
                sl = struct.unpack('>H', data[offset:offset + 2])[0]
                offset += 2
                vals.append(data[offset:offset + sl].decode('utf-8', errors='replace'))
                offset += sl
            return vals, offset
        elif t == SFSDataType.SFS_OBJECT:
            return self._decode_object(data, offset)
        elif t == SFSDataType.SFS_ARRAY:
            return self._decode_array(data, offset)
        else:
            raise SFSError(f"Unknown data type: {type_code}")

    def _varint(self, data, offset):
        if offset + 2 > len(data):
            raise SFSError("EOF reading varint")
        return struct.unpack('>H', data[offset:offset + 2])[0], offset + 2
