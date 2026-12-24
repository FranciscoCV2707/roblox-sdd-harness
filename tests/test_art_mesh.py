import json
import struct
import unittest

from tools.rbx.meshcheck import inspect


def triangle(change=lambda d: None):
    doc = dict(asset=dict(version="2.0"), buffers=[dict(byteLength=36)], scenes=[dict(nodes=[0])],
               nodes=[dict(mesh=0)], meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],
               bufferViews=[dict(buffer=0, byteLength=36)],
               accessors=[dict(bufferView=0, count=3, componentType=5126, type="VEC3")])
    change(doc)
    data = json.dumps(doc).encode()
    data += b" " * (-len(data) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 64+len(data), len(data), b"JSON") + data +
            struct.pack("<I4s9f", 36, b"BIN\0", 0,0,0, 1,0,0, 0,1,0))


class Mesh(unittest.TestCase):
    def test_instances(self):
        def add(doc):
            doc["nodes"].append(dict(mesh=0))
            doc["scenes"][0]["nodes"].append(1)
        self.assertEqual(inspect(triangle(add))["triangles"], 2)

    def test_refuse(self):
        for edit in (lambda d: d["buffers"][0].update(uri="../private"),
                     lambda d: d.update(images=[dict(uri="https://example.invalid")]),
                     lambda d: d["nodes"][0].update(children=[0]),
                     lambda d: d["accessors"][0].update(count=256)):
            with self.assertRaises(ValueError):
                inspect(triangle(edit))
        for data in (b"", triangle()[:-1], triangle()[:15]):
            with self.assertRaises(ValueError):
                inspect(data)
