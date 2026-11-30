import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sfs.types import SFSObject, SFSArray
from sfs.encoder import SFSEncoder
from sfs.decoder import SFSDecoder


def test_simple():
    obj = SFSObject()
    obj.put_utf_string('name', 'TestPlayer')
    obj.put_int('level', 25)
    obj.put_long('res', 9999999999)
    obj.put_double('ratio', 3.14159)
    obj.put_bool('active', True)
    enc = SFSEncoder()
    dec = SFSDecoder()
    encoded = enc.encode_message(1, 0, obj)
    packets = dec.feed(encoded)
    assert len(packets) == 1
    d = packets[0]['params']
    assert d.get('name') == 'TestPlayer'
    assert d.get('level') == 25
    assert d.get('res') == 9999999999
    assert abs(d.get('ratio') - 3.14159) < 0.00001
    assert d.get('active') is True


def test_nested():
    inner = SFSObject()
    inner.put_int('x', 100)
    inner.put_int('y', 200)
    arr = SFSArray()
    arr.add_int(1)
    arr.add_int(2)
    arr.add_int(3)
    outer = SFSObject()
    outer.put_sfs_object('pos', inner)
    outer.put_sfs_array('nums', arr)
    enc = SFSEncoder()
    dec = SFSDecoder()
    encoded = enc.encode_message(1, 0, outer)
    packets = dec.feed(encoded)
    d = packets[0]['params']
    pos = d.get('pos')
    assert pos.get('x') == 100 and pos.get('y') == 200
    nums = d.get('nums')
    assert nums.size() == 3 and nums.get(0) == 1


def test_fragmented():
    obj = SFSObject()
    obj.put_utf_string('c', 'init')
    obj.put_int('playerId', 12345)
    enc = SFSEncoder()
    dec = SFSDecoder()
    encoded = enc.encode_message(1, 0, obj)
    packets = []
    for i in range(len(encoded)):
        packets.extend(dec.feed(encoded[i:i + 1]))
    assert len(packets) == 1
    assert packets[0]['params'].get('c') == 'init'


def test_multiple():
    enc = SFSEncoder()
    dec = SFSDecoder()
    o1 = SFSObject()
    o1.put_utf_string('c', 'msg1')
    o2 = SFSObject()
    o2.put_utf_string('c', 'msg2')
    data = enc.encode_message(1, 0, o1) + enc.encode_message(1, 0, o2)
    packets = dec.feed(data)
    assert len(packets) == 2
    assert packets[0]['params'].get('c') == 'msg1'
    assert packets[1]['params'].get('c') == 'msg2'


def test_all_types():
    obj = SFSObject()
    obj.put_null('null_field')
    obj.put_bool('bool_field', False)
    obj.put_byte('byte_field', 42)
    obj.put_short('short_field', 12345)
    obj.put_int('int_field', 123456789)
    obj.put_long('long_field', 9999999999999)
    obj.put_double('double_field', 2.718281828)
    obj.put_utf_string('string_field', 'Hello World')
    obj.put_bool_array('bool_array', [True, False, True])
    obj.put_int_array('int_array', [1, 2, 3, 4, 5])
    obj.put_long_array('long_array', [100, 200, 300])
    obj.put_utf_string_array('str_array', ['one', 'two', 'three'])
    enc = SFSEncoder()
    dec = SFSDecoder()
    encoded = enc.encode_message(1, 0, obj)
    packets = dec.feed(encoded)
    d = packets[0]['params']
    assert d.get('null_field') is None
    assert d.get('bool_field') is False
    assert d.get('byte_field') == 42
    assert d.get('short_field') == 12345
    assert d.get('int_field') == 123456789
    assert d.get('long_field') == 9999999999999
    assert abs(d.get('double_field') - 2.718281828) < 1e-8
    assert d.get('string_field') == 'Hello World'
    assert d.get('bool_array') == [True, False, True]
    assert d.get('int_array') == [1, 2, 3, 4, 5]
    assert d.get('long_array') == [100, 200, 300]
    assert d.get('str_array') == ['one', 'two', 'three']


def test_compressed():
    obj = SFSObject()
    obj.put_utf_string('data', 'A' * 500)
    enc = SFSEncoder()
    dec = SFSDecoder()
    encoded = enc.encode_message(1, 0, obj, compress=True)
    packets = dec.feed(encoded)
    d = packets[0]['params']
    assert d.get('data') == 'A' * 500
