"""SFS2X Binary Protocol Type System - ALL 18 data types implemented."""
from enum import IntEnum


class SFSDataType(IntEnum):
    NULL = 0
    BOOL = 1
    BYTE = 2
    SHORT = 3
    INT = 4
    LONG = 5
    FLOAT = 6
    DOUBLE = 7
    UTF_STRING = 8
    BOOL_ARRAY = 9
    BYTE_ARRAY = 10
    SHORT_ARRAY = 11
    INT_ARRAY = 12
    LONG_ARRAY = 13
    FLOAT_ARRAY = 14
    DOUBLE_ARRAY = 15
    UTF_STRING_ARRAY = 16
    SFS_OBJECT = 17
    SFS_ARRAY = 18


class SFSObject:
    def __init__(self):
        self._data = {}
        self._types = {}

    def put_null(self, k):
        self._data[k] = None; self._types[k] = SFSDataType.NULL; return self
    def put_bool(self, k, v):
        self._data[k] = bool(v); self._types[k] = SFSDataType.BOOL; return self
    def put_byte(self, k, v):
        self._data[k] = int(v) & 0xFF; self._types[k] = SFSDataType.BYTE; return self
    def put_short(self, k, v):
        self._data[k] = int(v); self._types[k] = SFSDataType.SHORT; return self
    def put_int(self, k, v):
        self._data[k] = int(v); self._types[k] = SFSDataType.INT; return self
    def put_long(self, k, v):
        self._data[k] = int(v); self._types[k] = SFSDataType.LONG; return self
    def put_float(self, k, v):
        self._data[k] = float(v); self._types[k] = SFSDataType.FLOAT; return self
    def put_double(self, k, v):
        self._data[k] = float(v); self._types[k] = SFSDataType.DOUBLE; return self
    def put_utf_string(self, k, v):
        self._data[k] = str(v); self._types[k] = SFSDataType.UTF_STRING; return self
    def put_bool_array(self, k, v):
        self._data[k] = [bool(x) for x in v]; self._types[k] = SFSDataType.BOOL_ARRAY; return self
    def put_byte_array(self, k, v):
        self._data[k] = bytes(v); self._types[k] = SFSDataType.BYTE_ARRAY; return self
    def put_short_array(self, k, v):
        self._data[k] = [int(x) for x in v]; self._types[k] = SFSDataType.SHORT_ARRAY; return self
    def put_int_array(self, k, v):
        self._data[k] = [int(x) for x in v]; self._types[k] = SFSDataType.INT_ARRAY; return self
    def put_long_array(self, k, v):
        self._data[k] = [int(x) for x in v]; self._types[k] = SFSDataType.LONG_ARRAY; return self
    def put_float_array(self, k, v):
        self._data[k] = [float(x) for x in v]; self._types[k] = SFSDataType.FLOAT_ARRAY; return self
    def put_double_array(self, k, v):
        self._data[k] = [float(x) for x in v]; self._types[k] = SFSDataType.DOUBLE_ARRAY; return self
    def put_utf_string_array(self, k, v):
        self._data[k] = [str(x) for x in v]; self._types[k] = SFSDataType.UTF_STRING_ARRAY; return self
    def put_sfs_object(self, k, v):
        self._data[k] = v; self._types[k] = SFSDataType.SFS_OBJECT; return self
    def put_sfs_array(self, k, v):
        self._data[k] = v; self._types[k] = SFSDataType.SFS_ARRAY; return self

    def get(self, k, d=None):
        v = self._data.get(k, d); return v if v is not None else d
    def get_bool(self, k, d=False):
        v = self._data.get(k); return bool(v) if v is not None else d
    def get_byte(self, k, d=0):
        v = self._data.get(k); return int(v) if v is not None else d
    def get_short(self, k, d=0):
        v = self._data.get(k); return int(v) if v is not None else d
    def get_int(self, k, d=0):
        v = self._data.get(k); return int(v) if v is not None else d
    def get_long(self, k, d=0):
        v = self._data.get(k); return int(v) if v is not None else d
    def get_double(self, k, d=0.0):
        v = self._data.get(k); return float(v) if v is not None else d
    def get_utf_string(self, k, d=''):
        v = self._data.get(k); return str(v) if v is not None else d
    def get_sfs_object(self, k):
        v = self._data.get(k); return v if isinstance(v, SFSObject) else SFSObject()
    def get_sfs_array(self, k):
        v = self._data.get(k); return v if isinstance(v, SFSArray) else SFSArray()
    def get_byte_array(self, k, d=b''):
        v = self._data.get(k); return bytes(v) if v is not None else d
    def get_int_array(self, k, d=None):
        v = self._data.get(k); return [int(x) for x in v] if v is not None else (d or [])
    def get_utf_string_array(self, k, d=None):
        v = self._data.get(k); return [str(x) for x in v] if v is not None else (d or [])
    def get_type(self, k): return self._types.get(k)
    def get_keys(self): return list(self._data.keys())
    def contains_key(self, k): return k in self._data
    def to_dict(self):
        r = {}
        for k, v in self._data.items():
            if isinstance(v, SFSObject): r[k] = v.to_dict()
            elif isinstance(v, SFSArray): r[k] = v.to_list()
            else: r[k] = v
        return r


class SFSArray:
    def __init__(self):
        self._data = []; self._types = []
    def add_null(self): self._data.append(None); self._types.append(SFSDataType.NULL); return self
    def add_bool(self, v): self._data.append(bool(v)); self._types.append(SFSDataType.BOOL); return self
    def add_byte(self, v): self._data.append(int(v) & 0xFF); self._types.append(SFSDataType.BYTE); return self
    def add_short(self, v): self._data.append(int(v)); self._types.append(SFSDataType.SHORT); return self
    def add_int(self, v): self._data.append(int(v)); self._types.append(SFSDataType.INT); return self
    def add_long(self, v): self._data.append(int(v)); self._types.append(SFSDataType.LONG); return self
    def add_float(self, v): self._data.append(float(v)); self._types.append(SFSDataType.FLOAT); return self
    def add_double(self, v): self._data.append(float(v)); self._types.append(SFSDataType.DOUBLE); return self
    def add_utf_string(self, v): self._data.append(str(v)); self._types.append(SFSDataType.UTF_STRING); return self
    def add_sfs_object(self, v): self._data.append(v); self._types.append(SFSDataType.SFS_OBJECT); return self
    def add_sfs_array(self, v): self._data.append(v); self._types.append(SFSDataType.SFS_ARRAY); return self
    def get(self, i): return self._data[i]
    def size(self): return len(self._data)
    def to_list(self):
        r = []
        for v in self._data:
            if isinstance(v, SFSObject): r.append(v.to_dict())
            elif isinstance(v, SFSArray): r.append(v.to_list())
            else: r.append(v)
        return r
