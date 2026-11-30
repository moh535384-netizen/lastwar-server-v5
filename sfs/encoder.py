"""SFS2X Binary Encoder - ALL 18 types."""
import struct
import zlib
from .types import SFSDataType, SFSObject, SFSArray


class SFSEncoder:
    def encode_message(self, controller_id, action_id, params=None, compress=False):
        payload = bytearray()
        payload.append(controller_id)
        payload.append(action_id)
        if params:
            payload.append(SFSDataType.SFS_OBJECT)
            payload.extend(self.encode_object(params))
        else:
            payload.append(SFSDataType.NULL)
        if compress and len(payload) > 200:
            comp = zlib.compress(bytes(payload))
            body = bytearray()
            body.append(1)
            body.extend(struct.pack('>I', len(payload)))
            body.extend(comp)
        else:
            body = bytearray()
            body.append(0)
            body.extend(payload)
        result = bytearray()
        result.append(0x80)
        result.extend(struct.pack('>H', len(body)))
        result.extend(body)
        return bytes(result)

    def encode_object(self, obj):
        data = bytearray()
        keys = obj.get_keys()
        data.append(len(keys))
        for key in keys:
            value = obj._data[key]
            tc = obj._types[key]
            kb = key.encode('utf-8')
            data.append(len(kb))
            data.extend(kb)
            data.append(tc)
            data.extend(self._encode_value(value, tc))
        return bytes(data)

    def encode_array(self, arr):
        data = bytearray()
        data.extend(struct.pack('>H', arr.size()))
        for i in range(arr.size()):
            value = arr._data[i]
            tc = arr._types[i]
            data.append(tc)
            data.extend(self._encode_value(value, tc))
        return bytes(data)

    def _encode_value(self, value, type_code):
        t = SFSDataType(type_code)
        if t == SFSDataType.NULL:
            return b''
        elif t == SFSDataType.BOOL:
            return bytes([1 if value else 0])
        elif t == SFSDataType.BYTE:
            return struct.pack('>b', int(value))
        elif t == SFSDataType.SHORT:
            return struct.pack('>h', int(value))
        elif t == SFSDataType.INT:
            return struct.pack('>i', int(value))
        elif t == SFSDataType.LONG:
            return struct.pack('>q', int(value))
        elif t == SFSDataType.FLOAT:
            return struct.pack('>f', float(value))
        elif t == SFSDataType.DOUBLE:
            return struct.pack('>d', float(value))
        elif t == SFSDataType.UTF_STRING:
            e = str(value).encode('utf-8')
            return struct.pack('>H', len(e)) + e
        elif t == SFSDataType.BOOL_ARRAY:
            return struct.pack('>H', len(value)) + bytes([1 if v else 0 for v in value])
        elif t == SFSDataType.BYTE_ARRAY:
            return struct.pack('>H', len(value)) + bytes(value)
        elif t == SFSDataType.SHORT_ARRAY:
            return struct.pack('>H', len(value)) + struct.pack(f'>{len(value)}h', *value)
        elif t == SFSDataType.INT_ARRAY:
            return struct.pack('>H', len(value)) + struct.pack(f'>{len(value)}i', *value)
        elif t == SFSDataType.LONG_ARRAY:
            return struct.pack('>H', len(value)) + struct.pack(f'>{len(value)}q', *value)
        elif t == SFSDataType.FLOAT_ARRAY:
            return struct.pack('>H', len(value)) + struct.pack(f'>{len(value)}f', *value)
        elif t == SFSDataType.DOUBLE_ARRAY:
            return struct.pack('>H', len(value)) + struct.pack(f'>{len(value)}d', *value)
        elif t == SFSDataType.UTF_STRING_ARRAY:
            r = struct.pack('>H', len(value))
            for s in value:
                e = str(s).encode('utf-8')
                r += struct.pack('>H', len(e)) + e
            return r
        elif t == SFSDataType.SFS_OBJECT:
            return self.encode_object(value)
        elif t == SFSDataType.SFS_ARRAY:
            return self.encode_array(value)
        else:
            raise ValueError(f"Cannot encode type: {type_code}")
